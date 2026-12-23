"""DeepSeek 工具调用与日程操作的连接。"""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import requests


def tool(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required, "additionalProperties": False}}}

S = {"type": "string"}
IDENTITY = {"id": {"type": "integer", "description": "查询结果中的 id"}, "expected_date": {"type": "string", "description": "查询结果中的原日期"}, "expected_topic": {"type": "string", "description": "查询结果中的原主题"}}
TOOLS = [
    tool("list_schedules", "查询日程。修改或删除前必须先调用。", {"include_invalid": {"type": "boolean", "description": "是否包含已删除日程，默认为 false"}}, []),
    tool("create_schedule", "创建一条日程，日期必须明确。", {"date": S, "topic": S}, ["date", "topic"]),
    tool("update_schedule", "修改一条查询到的有效日程。", {**IDENTITY, "new_date": S, "new_topic": S}, ["id", "expected_date", "expected_topic"]),
    tool("delete_schedule", "将一条查询到的日程标为无效。", IDENTITY, ["id", "expected_date", "expected_topic"]),
]


class AgentError(Exception):
    pass


def execute(store, name, args):
    if not isinstance(args, dict):
        raise ValueError("工具参数必须是对象")
    if name == "list_schedules":
        value = args.get("include_invalid", False)
        if not isinstance(value, bool):
            raise ValueError("include_invalid 必须是布尔值")
        return store.list(value)
    if name == "create_schedule":
        return store.create(args["date"], args["topic"])
    if name in ("update_schedule", "delete_schedule"):
        return store.change(args["id"], args["expected_date"], args["expected_topic"],
                            new_date=args.get("new_date"), new_topic=args.get("new_topic"), delete=name == "delete_schedule")
    raise ValueError("未知工具")


def chat(config, store, history, user_text):
    key = config.get("deepseek_api_key", "").strip()
    if not key or key.startswith("请在这里"):
        raise AgentError("请先在 config.json 中填写 DeepSeek API Key，然后重新启动程序。")
    now = datetime.now(ZoneInfo(config.get("timezone", "Asia/Shanghai")))
    system = f'''你是中文日程管理助手。当前日期和时间：{now.strftime('%Y-%m-%d %H:%M %A')}，时区：{config.get('timezone', 'Asia/Shanghai')}。
你有查询、新增、修改、删除工具。日期必须转换为 YYYY-MM-DD，主题中可以包含时间。用户缺少日期、主题，或者要修改、删除的对象不明确时，先提问，不要猜测。相对日期根据当前日期和对话上下文判断。只能根据工具的执行结果声称操作成功。删除是将是否有效改为否。修改或删除前先查询，有多个候选时向用户确认具体目标。每次工具调用按顺序执行；必要时先查询再操作。查询结果没有日程时如实告知。回答简洁自然。'''
    messages = [{"role": "system", "content": system}, *history, {"role": "user", "content": user_text}]
    changes = []
    for _ in range(8):
        try:
            response = requests.post(config.get("deepseek_base_url", "https://api.deepseek.com").rstrip("/") + "/chat/completions",
                                     headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                                     json={"model": config.get("deepseek_model", "deepseek-flash"), "messages": messages,
                                           "tools": TOOLS, "tool_choice": "auto", "thinking": {"type": "disabled"}},
                                     timeout=float(config.get("request_timeout_seconds", 90)))
            response.raise_for_status()
            message = response.json()["choices"][0]["message"]
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            detail = f"（HTTP {status}）" if status else ""
            prefix = "；本次已完成：" + "、".join(changes) if changes else ""
            raise AgentError("DeepSeek 请求失败" + detail + "，请检查 API Key、余额、网络和模型配置" + prefix) from exc
        calls = message.get("tool_calls") or []
        if not calls:
            text = message.get("content")
            if not text:
                raise AgentError("模型没有返回有效答复。" + ("已完成：" + "、".join(changes) if changes else ""))
            return text
        messages.append(message)
        for call in calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments", "{}"))
                result = execute(store, name, args)
                payload = {"success": True, "data": result}
                if name != "list_schedules":
                    changes.append({"create_schedule": "创建", "update_schedule": "修改", "delete_schedule": "删除"}.get(name, name) + f"日程：{result['日期']} {result['主题']}")
            except (ValueError, KeyError, TypeError, OSError, xlrd_error()) as exc:
                payload = {"success": False, "error": str(exc)}
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(payload, ensure_ascii=False)})
    raise AgentError("模型工具调用次数过多，请拆分请求。" + ("已完成：" + "、".join(changes) if changes else ""))


def xlrd_error():
    import xlrd
    return xlrd.XLRDError
