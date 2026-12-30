"""Actual stdio MCP checks. Default is read-only; --run sends a harmless live test."""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--reuse-existing', action='store_true')
    parser.add_argument('--observe')
    parser.add_argument('--window', help='JSON target object returned by --observe')
    parser.add_argument('--region', help='JSON left/top/width/height in the coordinate_space reported by observe')
    parser.add_argument('--monitor', action='store_true', help='Explicitly opt into full-monitor capture')
    parser.add_argument('--finish')
    parser.add_argument('--evidence', help='Actual observed evidence required when recording a verified finish')
    parser.add_argument('--cancel')
    args = parser.parse_args()
    if args.finish and not (args.evidence and args.evidence.strip()):
        parser.error('--finish requires --evidence describing the result you actually verified')
    env = {key: os.environ[key] for key in ('SKYDIVE_WINDOWS_CLIENT', 'SKYDIVE_STATE_DIR') if key in os.environ}
    async with Client(StdioServerParameters(command=sys.executable, args=[str(ROOT / 'server.py')], env=env)) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert names == {'skydive_run','skydive_status','skydive_observe','skydive_finish','skydive_cancel'}, names
        if args.run:
            name, fields = 'skydive_run', {'prompt': '연결 확인 테스트입니다. 컴퓨터를 조작하거나 파일을 변경하지 말고 화면에 SKYDIVE_LIFECYCLE_OK 라고만 답해 주세요.', 'reuse_existing': args.reuse_existing, 'ttl_seconds': 300}
        elif args.observe:
            name, fields = 'skydive_observe', {'task_id': args.observe}
            if args.window: fields['window'] = json.loads(args.window)
            if args.region: fields.update(capture_mode='region', region=json.loads(args.region))
            if args.monitor: fields['capture_mode'] = 'monitor'
        elif args.finish:
            name, fields = 'skydive_finish', {'task_id': args.finish, 'outcome': 'verified', 'evidence': args.evidence}
        elif args.cancel:
            name, fields = 'skydive_cancel', {'task_id': args.cancel, 'reason': 'Integration test cleanup'}
        else:
            name, fields = 'skydive_status', {}
        result = await client.call_tool(name, fields)
        data = result.structured_content or json.loads(result.content[0].text)
        if args.observe and not result.is_error:
            has_image = any(c.type == 'image' for c in result.content)
            if args.window or args.region or args.monitor: assert has_image, 'No requested MCP image returned'
            else: assert not has_image and data['capture']['status'] == 'selection_required'
            print(json.dumps({'tool_count':len(names), 'task_id':data['task_id'], 'capture':data['capture'], 'capture_targets':data.get('capture_targets'), 'image_returned':has_image}, ensure_ascii=False))
        else:
            print(json.dumps({'tool_count':len(names), 'is_error':result.is_error, 'result':data}, ensure_ascii=False))
        assert not result.is_error, data
        assert data.get('ok', True), data

if __name__ == '__main__':
    asyncio.run(main())
