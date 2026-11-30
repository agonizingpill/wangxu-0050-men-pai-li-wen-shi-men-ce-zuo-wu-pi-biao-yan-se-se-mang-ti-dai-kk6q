# 门牌理 · 温室门侧作物批标颜色色盲替代

松东社区温室用门侧批牌区别同一屋内的托盘和入棚批号。三名值班员发现强光会冲淡底色，低对比印品在昏暗处常被认错，临时用新牌叠盖旧牌让接班人难以追溯。本 API 结合读样历史筛选有辨别力的印面特征，实际试读覆盖两类辨色能力和两种光线，最后由场地主任核验实物拔牌和安装。

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl http://127.0.0.1:18629/health
docker compose down -v --remove-orphans
```

网关 18629，API 19629，PostgreSQL 18129。Python 3.11/FastAPI 负责接口，任务进程读取 PostgreSQL 队列，Redis 负责心跳，Nginx 转发 HTTP JSON。接口契约在 `GET /openapi.json`。本机可在 `backend` 安装 requirements 并配置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID`，运行 `uvicorn main:app` 和 `python -m core.queue_worker`。示例设置启用 `SEED_DEMO`。账户 admin、operator、viewer，口令依次为 admin-wangxu-demo、operator-wangxu-demo、viewer-wangxu-demo。管理员可登记校准和签安装，操作员登记田批和现场凭据，三角色查询批牌状态。

1. 09:00 查松东棚 `BAY-A01`，原薄荷标签 `MARK-OLD` 占 03 槽。
2. 09:10 印制三角形 `MARK-TRI`，对比 0.95、轮廓区分 0.94。
3. 09:30 使用 72 条已标记辨认训练衡量印面特征，通过后送门口。
4. 10:10 先做正常辨色读者两种光线，在受限辨色读者昏暗条件下出现圆形误读，系统拒绝签装。
5. 10:45 找第二位受限辨色读者补纯图形检查，识别为三角形。
6. 11:05 管理员核对旧牌取下，登记 `CLIP-NEW` 与 `WIT-014`，事务内旧牌退出，新牌唯一占槽。

ReliefF 对四列分别按训练范围缩放，按查询样本的五个同类近邻与五个异类近邻的平均位差估计权重。候选只使用正权特征做五近邻参考表决，成功率至少 0.6 才进入实际试读签装。凭据关联原训练摘要和实际印片。同一槽位通过 PostgreSQL 行锁串行落位。印片枚举在迁移 010 和 `domain/designs.py`，读样条件和分组记在迁移 020 及 `domain/site_reads.py`。演示作物和读者数据均为合成。许可证见 LICENSE。

## 相邻两槽互换批牌

同一棚内相邻两槽的图形对调时，逐槽换会让两边一度共用同一图形，所以互换必须整体办理：两张新牌一起筛、一起试读、一起签装。位置为 `POST /swaps` 创建、`POST /swaps/{id}/reads` 记试读、`POST /swaps/{id}/sign` 签装、`GET /swaps/{id}` 取回执。相关结构在迁移 040 与 `domain/swaps.py`。

```sh
# 前提：两槽相邻（同棚、槽号差 1）且都已挂牌；两张新牌仍是 draft，且图形正好互换——
# 第一槽的新牌取第二槽旧牌的图形，第二槽的新牌取第一槽旧牌的图形。新牌各自沿用本槽批号。
TOKEN=$(curl -s -X POST :19629/auth/login -d '{"username":"operator","password":"operator-wangxu-demo"}' \
  -H 'content-type: application/json' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s -X POST :19629/swaps -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"first_bay":"BAY-A01","second_bay":"BAY-A02","first_marker":"MARK-NA","second_marker":"MARK-NB"}'
```

`POST /swaps` 用同一批参考读样，对两张新牌各带墨色、去掉墨色各筛一遍，共四次都须达到原门槛 0.6，四次摘要一致（`domain/relieff.py` 的 `with_ink` / `without_ink` 变体）。试读凭据按「读者×辨色能力×光线」记录：`standard` 与 `reduced_colour` 两类读者在 `dim`、`bright` 两种光下遮色试读，每一步都要同一个读者一口气把两槽的批号与图形都报对，四种情形都覆盖才允许签装。缺哪一组会在 409 里点名。

签装在一个事务内完成两槽对调：先锁两槽与四张牌，复核两张旧牌仍各自在原槽（若期间被单槽更换或位置已变，直接拒绝），再把两旧牌置 `retired`、两新牌置 `active`、两槽挂点与批号一并更新。回执按 `registration` 幂等：同一登记号重试（掉线拿回原回执）返回既有凭据，不重复签装；同一登记号指向别的互换则 409。`GET /swaps/{id}` 能查四次筛判明细（含各自 `training_sha256`）与成对试读凭据。

