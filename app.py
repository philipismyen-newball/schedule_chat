"""启动：python app.py。"""
import json
import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from agent import AgentError, chat
from storage import ScheduleStore

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 64 * 1024
store = ScheduleStore(ROOT / 'data' / 'schedules.xls')


def load_config():
    path = ROOT / 'config.json'
    if not path.exists():
        raise AgentError('找不到 config.json，请复制 config.example.json 为 config.json 并填写 API Key。')
    try:
        config = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(config, dict):
            raise ValueError('配置应为 JSON 对象')
        if os.environ.get('DEEPSEEK_API_KEY'):
            config['deepseek_api_key'] = os.environ['DEEPSEEK_API_KEY']
        return config
    except (ValueError, OSError) as exc:
        raise AgentError('读取 config.json 失败，请检查 JSON 格式。') from exc


@app.get('/')
def index():
    return render_template('index.html')


@app.post('/api/chat')
def api_chat():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='请求格式不正确。'), 400
    text = data.get('message')
    history = data.get('history', [])
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        return jsonify(error='请输入不超过 2000 字的消息。'), 400
    if not isinstance(history, list) or len(history) > 20 or any(not isinstance(m, dict) or m.get('role') not in ('user', 'assistant') or not isinstance(m.get('content'), str) or len(m['content']) > 5000 for m in history):
        return jsonify(error='聊天历史格式不正确。'), 400
    history = [{'role': m['role'], 'content': m['content']} for m in history]
    try:
        return jsonify(reply=chat(load_config(), store, history, text.strip()))
    except AgentError as exc:
        return jsonify(error=str(exc)), 502
    except Exception:
        app.logger.exception('处理日程请求失败')
        return jsonify(error='处理失败，请查看终端日志。若请求中途失败，请先查询日程确认是否已写入。'), 500


if __name__ == '__main__':
    try:
        cfg = load_config()
        app.run(host=cfg.get('host', '127.0.0.1'), port=int(cfg.get('port', 5000)), debug=False, threaded=True)
    except AgentError as exc:
        print(exc)
