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
