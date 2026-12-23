import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import xlrd
import requests
from storage import ScheduleStore
from agent import chat, AgentError
import app


class FakeResponse:
    def __init__(self, message): self.message = message
    def raise_for_status(self): pass
    def json(self): return {'choices': [{'message': self.message}]}


def call(name, args, call_id='call_1'):
    return {'role': 'assistant', 'content': None, 'tool_calls': [{'id': call_id, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(args, ensure_ascii=False)}}]}


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'schedules.xls'
        self.store = ScheduleStore(self.path)
        self.config = {'deepseek_api_key': 'test-key', 'timezone': 'Asia/Shanghai'}

    def tearDown(self): self.tmp.cleanup()

    def test_real_xls_crud_and_invalid_update(self):
        item = self.store.create('2026-12-24', '下午三点项目会')
        sheet = xlrd.open_workbook(str(self.path)).sheet_by_index(0)
        self.assertEqual(sheet.row_values(0), ['日期', '主题', '是否有效'])
        self.assertEqual(sheet.row_values(1), ['2026-12-24', '下午三点项目会', '是'])
        self.store.change(item['id'], '2026-12-24', '下午三点项目会', new_date='2026-12-25')
        with self.assertRaises(ValueError):
            self.store.change(item['id'], '2026-12-24', '下午三点项目会', delete=True)
        self.store.change(item['id'], '2026-12-25', '下午三点项目会', delete=True)
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.store.list(True)[0]['是否有效'], '否')
        with self.assertRaises(ValueError): self.store.create('2026-02-30', '错误日期')

    @patch('agent.requests.post')
    def test_model_tool_loop_and_http_endpoint(self, post):
        post.side_effect = [FakeResponse(call('create_schedule', {'date': '2026-12-24', 'topic': '开会'})), FakeResponse({'role': 'assistant', 'content': '已经创建日程。'})]
        with patch.object(app, 'store', self.store), patch.object(app, 'load_config', return_value=self.config):
            response = app.app.test_client().post('/api/chat', json={'message': '明天开会', 'history': []})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['reply'], '已经创建日程。')
        self.assertEqual(self.store.list()[0]['主题'], '开会')
        tool_message = post.call_args_list[1].kwargs['json']['messages'][-1]
        self.assertTrue(json.loads(tool_message['content'])['success'])
        self.assertEqual(app.app.test_client().get('/').status_code, 200)

    @patch('agent.requests.post')
    def test_failure_after_write_reports_completed_change(self, post):
        post.side_effect = [FakeResponse(call('create_schedule', {'date': '2026-12-24', 'topic': '开会'})), requests.Timeout()]
        with self.assertRaises(AgentError) as err: chat(self.config, self.store, [], '明天开会')
        self.assertIn('本次已完成', str(err.exception))
        self.assertEqual(len(self.store.list()), 1)

    def test_api_validates_request(self):
        client = app.app.test_client()
        self.assertEqual(client.post('/api/chat', json={'message': ''}).status_code, 400)
        self.assertEqual(client.post('/api/chat', json={'message': '你好', 'history': [{'role': 'system', 'content': 'x'}]}).status_code, 400)


if __name__ == '__main__': unittest.main()
