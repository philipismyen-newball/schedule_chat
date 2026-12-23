# 日程管理 Chat (AI 生成)

Python + Flask 前后端项目，通过 DeepSeek 理解自然语言，调用 Python 日程工具，数据保存到真正的 Excel 97-2003 `.xls` 文件中。

## 1. 准备

安装 Python 3.10 或更高版本，并准备一个已开通且有余额的 DeepSeek API Key。API 调用会产生费用，网络需能访问 `https://api.deepseek.com`。

### Windows PowerShell

解压后打开文件夹，在地址栏输入 `powershell` 并回车，然后依次执行：

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item config.example.json config.json
notepad config.json
```

### Ubuntu / macOS

进入解压后的项目目录，然后执行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp config.example.json config.json
nano config.json
```

如果 Ubuntu 提示没有 venv，可先安装系统对应的 `python3-venv` 包。

## 2. 配置 API Key

打开 `config.json`，将 `deepseek_api_key` 的值替换成你自己的密钥，保留双引号：

```json
"deepseek_api_key": "sk-你的真实密钥"
```

其余设置可先保持默认。请勿把包含真实密钥的配置文件上传到公开仓库。也可以使用环境变量 `DEEPSEEK_API_KEY`，环境变量优先；仍需存在 `config.json`。

默认模型为 `deepseek-flash`，可在配置中修改。日期理解使用配置的 `timezone`，默认为北京时间 `Asia/Shanghai`；系统时钟应准确。

## 3. 启动

Windows：

```powershell
.\.venv\Scripts\python.exe app.py
```

Ubuntu / macOS：

```bash
.venv/bin/python app.py
```

浏览器访问 **http://127.0.0.1:5000**，终端保持打开。按 Ctrl+C 停止。

试试：

- “明天下午三点开项目会议”
- “我这周有哪些日程？”
- “把明天的项目会议改到后天”
- “删除后天的项目会议”

日期缺失或者修改目标不明确时，助手会尝试追问。回复模型存在不确定性，请留意确认。发送消息时，最近 20 条聊天记录及必要的工具结果会发送给 DeepSeek，勿输入不希望发送的数据。

## 4. 数据与项目结构

首次成功创建日程时，自动创建 `data/schedules.xls`。三列依次为 **日期、主题、是否有效**。日期按 `YYYY-MM-DD` 保存，时间放在主题里。删除是将“是否有效”改为“否”，可以追溯。默认查询有效日程。聊天记录只保留在当前页面内，刷新后清空；已写入 XLS 的日程仍在。

```text
app.py                 Web 服务与聊天接口
agent.py               DeepSeek API、工具定义与调用
storage.py             XLS 读写和日程操作
config.example.json    配置模板
requirements.txt       Python 依赖
templates/index.html   聊天页面
static/                页面样式和脚本
tests/                 自动化测试
data/schedules.xls     运行时生成的数据文件
```

建议定期备份 `data/schedules.xls`。本版本适合本机单用户使用：不要同时用 Excel 打开并编辑该文件，也不要同时启动多个程序进程操作同一文件。程序写入时重建表格，因此请勿在此文件中添加其他工作表、公式或格式；如需手动编辑，保持三列表头、有效标记“是/否”和日期格式。XLS 最多 65536 行（含表头）。

## 5. 常见问题

- **找不到 config.json**：复制 `config.example.json` 并改名，再填写密钥。
- **HTTP 401 / 402**：检查 API Key 是否正确、账户余额与服务状态。
- **请求失败或超时**：检查网络是否能访问 DeepSeek。请求中途失败时，操作可能已经写入，请先查询日程确认，不要盲目重复创建。
- **端口被占用**：修改 `config.json` 中的 `port`，并用新端口访问。
- **XLS 写入失败**：关闭 Excel 后重试，并检查 `data` 目录的权限。

## 6. 测试

```bash
python -m unittest discover -s tests -v
```

自动化测试使用模拟 API，不会调用 DeepSeek 或产生费用。真实 API 需要填入有效 Key 后手动联调。
