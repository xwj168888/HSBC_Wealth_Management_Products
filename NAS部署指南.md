# NAS 容器部署指南 — 汇丰中国结构性存款产品浏览系统

## 适用环境

- **群晖 DSM** (Synology DiskStation Manager) 7.x+
- **威联通 QNAP** (Container Station)
- **绿联 UGOS** / **极空间** / **UNRAID** / 任何支持 Docker 的 NAS
- 也适用于 Linux 服务器 (Ubuntu/Debian/CentOS)

## 部署前准备

### 1. 将代码克隆到 NAS

```bash
# 在 NAS 上（SSH 登录或通过 File Station）
git clone https://github.com/xwj168888/HSBC_Wealth_Management_Products.git /volume1/docker/hsbc-products/
cd /volume1/docker/hsbc-products/
```

### 2. 确保 product.pdf 主目录就位

将每月从汇丰官网下载的 `product.pdf` 放入项目根目录：
```
/volume1/docker/hsbc-products/product.pdf
```
下载地址: https://www.hsbc.com.cn/content/dam/hsbc/cn/docs/investment/structured/product.pdf

## 部署方式一：Docker Compose（推荐）

### 步骤

```bash
# 1. 进入项目目录
cd /volume1/docker/hsbc-products/

# 2. 构建并启动
docker-compose up -d --build

# 3. 查看日志确认启动
docker-compose logs -f

# 4. 浏览器访问
# http://<NAS_IP>:8080/
```

### 首次导入数据

容器启动后，页面会显示空列表（无产品）。点击右上角 **"导入全量产品"** 按钮，选择 `product.pdf`，等待 5-15 分钟完成初次导入。

或者进入容器执行命令行导入：

```bash
docker exec -it hsbc-structured-products python full_pipeline.py
```

### 停止/重启

```bash
docker-compose stop      # 停止
docker-compose start     # 启动
docker-compose restart   # 重启
docker-compose down      # 停止并删除容器
```

## 部署方式二：群晖 Docker 套件 GUI

### 步骤

1. 打开 **Container Manager**（套件中心安装）
2. **注册表** → 搜索 `python:3.12-slim` → 下载
3. 进入项目目录，构建镜像：
   ```
   ssh admin@<NAS_IP>
   cd /volume1/docker/hsbc-products/
   docker build -t hsbc-products .
   ```
4. **Container Manager** → **容器** → **新增**
5. 选择 `hsbc-products` 镜像
6. **端口设置**: 本地端口 `8080` → 容器端口 `8080`
7. **存储空间**: 添加以下映射
   | 本地路径 | 挂载路径 | 权限 |
   |----------|----------|------|
   | `/volume1/docker/hsbc-products/products/` | `/app/products` | 读写 |
   | `/volume1/docker/hsbc-products/products_data.json` | `/app/products_data.json` | 读写 |
   | `/volume1/docker/hsbc-products/index.html` | `/app/index.html` | 读写 |
   | `/volume1/docker/hsbc-products/product.pdf` | `/app/product.pdf` | 只读 |
8. **环境变量**: `TZ=Asia/Shanghai`
9. 勾选 **启用自动重新启动**
10. 启动容器

## 部署方式三：手动 Docker 命令

```bash
# 构建镜像
docker build -t hsbc-products /volume1/docker/hsbc-products/

# 运行容器
docker run -d \
  --name hsbc-structured-products \
  --restart unless-stopped \
  -p 8080:8080 \
  -e TZ=Asia/Shanghai \
  -v /volume1/docker/hsbc-products/products:/app/products \
  -v /volume1/docker/hsbc-products/products_data.json:/app/products_data.json \
  -v /volume1/docker/hsbc-products/index.html:/app/index.html \
  -v /volume1/docker/hsbc-products/product.pdf:/app/product.pdf:ro \
  hsbc-products
```

## 端口说明

| 服务 | 默认端口 | 说明 |
|------|----------|------|
| Web 界面 | 8080 | 产品浏览页面 + API |
| 如需修改 | 编辑 `docker-compose.yml` 中 `ports` 映射 | 如 `9090:8080` |

## 每月更新流程

### 自动方式（Web）

1. 浏览器打开 `http://<NAS_IP>:8080/`
2. 从汇丰官网下载最新 `product.pdf` 到本地
3. 点击 **"导入全量产品"** → 选择新下载的 PDF
4. 等待进度条完成，页面自动刷新

### 手动方式（命令行）

```bash
# SSH 登录 NAS
ssh admin@<NAS_IP>

# 下载最新的 product.pdf (或手动上传)
cd /volume1/docker/hsbc-products/

# 进入容器执行全量导入
docker exec -it hsbc-structured-products python full_pipeline.py

# 或分步执行
docker exec -it hsbc-structured-products python parse_and_download.py
docker exec -it hsbc-structured-products python extract_products.py
docker exec -it hsbc-structured-products python build_web.py
```

### 定时自动执行（Cron）

在 NAS 上设置每月自动更新：

```bash
# 编辑 crontab
crontab -e

# 添加：每月 5 号凌晨 3 点执行
# (需先配置 product.pdf 的自动下载)
0 3 5 * * docker exec hsbc-structured-products python full_pipeline.py >> /volume1/docker/hsbc-products/cron.log 2>&1
```

## 数据持久化说明

以下目录/文件挂载到宿主机，容器重启/重建不会丢失：

| 容器路径 | 持久化 | 说明 |
|----------|--------|------|
| `/app/products/` | ✅ | 产品 PDF（按币种分子目录） |
| `/app/products_data.json` | ✅ | 产品元数据 |
| `/app/index.html` | ✅ | 生成的网页 |

## 故障排查

### 容器无法启动
```bash
docker logs hsbc-structured-products  # 查看日志
```

### 端口冲突
修改 `docker-compose.yml` 中的端口映射，如 `9090:8080`

### PDF 导入失败
- 确认 `product.pdf` 已挂载到容器内
- 确认网络可访问 `www.hsbc.com.cn`（容器内测试：`docker exec hsbc-structured-products curl -I https://www.hsbc.com.cn`）

### 内存不足
下载大量 PDF 时可能内存不足。在 Docker 中限制：
```yaml
# docker-compose.yml
services:
  hsbc-products:
    # ...
    deploy:
      resources:
        limits:
          memory: 512M
```

## 外网访问（可选）

如需在外网访问，可通过以下方式：
1. **群晖反向代理**: 控制面板 → 登录门户 → 高级 → 反向代理
2. **Cloudflare Tunnel**: `cloudflared tunnel create hsbc-products`
3. **frp/ngrok 内网穿透**

> ⚠️ 安全提醒：暴露到公网时建议配置 HTTPS 和访问认证。
