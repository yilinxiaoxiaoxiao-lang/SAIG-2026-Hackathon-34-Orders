# Codex 6.3 Astra 打包与部署工程工单：华为云 2核 2G 专属 14 项目一键部署包（T03 + T04 + T05 + #33）

## 目标
为用户的 **华为云 2核 2G Linux 服务器** 构建一套**开箱即用、防 OOM、零路径报错**的完整部署包（放在 `g:\Workspace\SAGI大赛\deploy_huawei_2c2g\`），包含以下 **14 个精选项目** + 云端总控门户：
- **T03 陶仙居餐饮（5 个）**：`order_17_noodle_order` (`:8017`), `order_18_voice_ledger` (`:8018`), `order_19_review_reply` (`:8019`), `order_20_brand_visual` (`:8020`), `order_21_loyalty` (`:8021`)
- **T04 墨以文化（4 个）**：`order_22_cultural_merch` (`:8022`), `order_23_old_street_story` (`:8023`), `order_24_event_plan` (`:8024`), `order_25_aigc_mark` (`:8025`)
- **T05 蜂鸟创意（4 个）**：`order_26_event_3d` (`:8026`), `order_27_bom_quote` (`:8027`), `order_28_site_checkin` (`:8028`), `order_29_print` (`:8029`)
- **T06 精选（1 个）**：`order_33_capsule` (`:8033`)

## 必须落地的 5 项工程细节（专治 2核 2G 内存瓶颈与 Linux 跨平台坑！）
1. **精简纯净拷贝（严禁打包垃圾/临时/大体积无效文件）**：
   - 在 `deploy_huawei_2c2g/bundle/` 下组装 `shared/`、`portal/` 和上述 14 个 `orders/order_*` 目录；
   - **严格排除**：`.venv/`、`__pycache__/`、`.qa/`、`*.log`、`*.zip`（超大打包缓存如 100MB 临时压缩包除外，保留必要演示素材与预设成品图）、`tmp*`、**以及绝对禁止打包 `.env` 密钥文件**（仅放 `.env.example`，让用户在服务器通过总控台密码掩码弹窗或本机 `scp` 单独安全上传 `.env`！）。
2. **修复公网 IP 跨端口硬编码（保证手机/电脑公网打开 100% 正常）**：
   - 在拷贝到 `bundle/` 内的前端 HTML/JS 中，把浏览器端指向 `http://127.0.0.1:8000`、`http://127.0.0.1:8017`、`http://127.0.0.1:8021` 等绝对本机链接自动替换为动态主机地址（例如 `window.location.protocol + '//' + window.location.hostname + ':8017'`），这样无论用华为云公网 IP 还是域名访问，总控门户跳转、`#21 ↔ #17` 后厨链接、语音脚本加载全部 100% 畅通！
   - 保留后端服务器内部互调（如 `#21` 后端调用 `http://127.0.0.1:8017/api/menu`）走本机回环 `127.0.0.1`，零公网延迟！
   - 为云端门户 `bundle/portal/server.py` 与 `index.html` 定制 14 项目专属清单（仅展示这 14 个已部署项目，默认按 `T03 / T04 / T05 / T06` 分组显示，门户默认监听 `:8000` 且 Nginx 反代到 `:80`）。
3. **2核 2G 专属内存保护与进程管理器（`bundle/saig_cloud_manager.py`）**：
   - 2核 2G 跑 14 个 FastAPI 服务最怕内存爆掉！编写一个轻量进程守护脚本 `saig_cloud_manager.py`：
     - 统一注入 `MALLOC_ARENA_MAX=2`、`OMP_NUM_THREADS=1`、`OPENBLAS_NUM_THREADS=1`、`PYTHONUNBUFFERED=1` 压低每个 Python 进程内存；
     - 每个服务严格单 worker 启动（`uvicorn app:app --host 0.0.0.0 --port XXXX --workers 1 --no-access-log`）；
     - 错峰启动（每 0.6s 起一个，避免 14 个服务同时启动把 2核 CPU 打满卡死），提供 `status` / `start` / `stop` / `restart` 与自动拉起崩溃进程；
     - 在 `bundle/requirements-cloud.txt` 中汇总 14 个项目所需全部轻量 Python 依赖（`fastapi`, `uvicorn[standard]`, `httpx`, `pillow`, `openpyxl`, `pydantic`, `python-multipart`, `reportlab`, `qrcode`, `numpy`, `opencv-python-headless`, `pypdf` 等；**不装重型本地 Torch/Whisper 大模型**，避免撑爆 2G 内存，语音转写走云端 API 或浏览器语音）。
4. **一键部署脚本 `bundle/deploy_huawei.sh`（兼容 Ubuntu / Debian / OpenEuler / CentOS）**：
   - 自动检测并创建 **2 GB Swap 交换分区**（`/swapfile`，2核 2G 防 OOM 神器！）；
   - 自动安装 `python3`, `python3-venv`, `ffmpeg`, `nginx`, 以及中文字体（`fonts-noto-cjk` / `wqy-zenhei`，确保 Linux 下 Pillow/ReportLab 渲染中文海报和 PDF 不乱码！）；
   - 自动创建 `/opt/saig-cloud/.venv` 并用国内清华/阿里云 pip 镜像极速安装 `requirements-cloud.txt`；
   - 自动配置 Nginx（80 端口反代总控门户 `:8000`）与 `systemd` 开机自启服务 `saig-cloud.service`；
   - 启动完毕后自动轮询健康检查全部 14+1 个端口并打印公网访问链接清单！
5. **打包输出与验收**：
   - 使用 Python `tarfile` 生成紧凑压缩包：`g:\Workspace\SAGI大赛\deploy_huawei_2c2g\saig_huawei_14apps.tar.gz`（校验压缩包完整性、无 `.env` 泄露、体积合理）；
   - 生成清晰小白也能 2 分钟搞定的部署文档：`g:\Workspace\SAGI大赛\deploy_huawei_2c2g\华为云2核2G一键部署指南.md`（写清华为云安全组需要放行的端口：`80, 443, 8000, 8017-8029, 8033`，以及 2 条上传与启动命令）；
   - 校验 `bundle/saig_cloud_manager.py` 和修改后的脚本 `python -m py_compile` 全部通过，并检查 `deploy_huawei.sh` 为 Unix `LF` 换行符（无 `\r\n` 导致 Linux 报错！）。
