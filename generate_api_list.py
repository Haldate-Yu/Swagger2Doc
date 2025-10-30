#!/usr/bin/env python
# -*- coding:utf-8 -*-
import json
import os
import sys
import time
import urllib.parse
from docxtpl import DocxTemplate

# 解析 $ref / originalRef 到 definitions
def _resolve_def(schema: dict, json_data: dict):
    if isinstance(schema, dict):
        if '$ref' in schema:
            ref = urllib.parse.unquote(str.replace(schema['$ref'], '#/definitions/', ''))
            return json_data.get('definitions', {}).get(ref, schema)
        if 'originalRef' in schema:
            ref = schema['originalRef']
            return json_data.get('definitions', {}).get(ref, schema)
    return schema

# 仅收集简要字段名与类型，最多收集 max_fields 项；优先聚焦 data 节点
def _collect_brief_fields_from_schema(schema: dict, json_data: dict, prefer_data=True, max_fields=8):
    schema = _resolve_def(schema, json_data)
    names = []

    def push(name, field):
        # 组合：字段路径 + (类型) + ：描述
        t = field.get('type', '') if isinstance(field, dict) else ''
        d = field.get('description', '') if isinstance(field, dict) else ''
        text = name
        if t:
            text += f"({t})"
        if d:
            text += f"：{d}"
        names.append(text)

    if not isinstance(schema, dict):
        return ""

    # 顶层对象：优先 data 节点，其次顶层 properties
    if schema.get('type') == 'object' or 'properties' in schema:
        props = schema.get('properties', {})
        if prefer_data and 'data' in props and isinstance(props['data'], dict):
            data_node = _resolve_def(props['data'], json_data)
            if isinstance(data_node, dict) and (data_node.get('type') == 'object' or 'properties' in data_node):
                for k, v in (data_node.get('properties', {}) or {}).items():
                    push(f"data.{k}", v)
                    if len(names) >= max_fields:
                        break
                return "、".join(names)
        for k, v in props.items():
            push(k, v)
            if len(names) >= max_fields:
                break
        return "、".join(names)

    # 顶层数组：优先 items 为对象的 properties
    if schema.get('type') == 'array' and 'items' in schema:
        items = _resolve_def(schema['items'], json_data)
        if isinstance(items, dict) and (items.get('type') == 'object' or 'properties' in items):
            for k, v in (items.get('properties', {}) or {}).items():
                push(f"[].{k}", v)
                if len(names) >= max_fields:
                    break
            return "、".join(names)
        # items 为原始类型
        push("[]", items)
        return "、".join(names)

    return ""

def _build_input_brief(meta: dict, json_data: dict, max_fields=8):
    # 遍历 parameters，非 body：name(type)；body：聚焦 schema 的字段（带 body. 前缀）
    briefs = []
    for p in meta.get('parameters', []) or []:
        if p.get('in') == 'body' and 'schema' in p:
            parent = p.get('name', 'body')
            if parent == 'jsonObject':
                parent = 'body'
            schema = p['schema']
            text = _collect_brief_fields_from_schema(schema, json_data, prefer_data=True, max_fields=max_fields)
            if text:
                # 为 body 字段加层级前缀，保留类型与描述
                items = [i.strip() for i in text.split('、') if i.strip()]
                items = [f"{parent}.{i}" for i in items]
                briefs.extend(items)
        else:
            # 非 body 参数：包含类型与描述
            name = p.get('name', '')
            t = p.get('type', '')
            d = p.get('description', '')
            if name:
                text = name
                if t:
                    text += f"({t})"
                if d:
                    text += f"：{d}"
                briefs.append(text)
    if not briefs:
        return "无"
    return "、".join(briefs[:max_fields])

def _build_output_brief(meta: dict, json_data: dict, max_fields=8):
    # 从 responses 里取 200 的 schema，优先 data 节点
    responses = meta.get('responses', {}) or {}
    s200 = responses.get('200', {})
    schema = s200.get('schema')
    if not isinstance(schema, dict):
        return "无"
    # 输出简要描述同样携带类型与字段描述
    text = _collect_brief_fields_from_schema(schema, json_data, prefer_data=True, max_fields=max_fields)
    return text or "无"

def load_json(file_path: str) -> dict:
    with open(file_path, 'r', encoding='utf8') as fp:
        return json.load(fp)

def build_api_list(json_data: dict):
    """
    构建接口清单（4列）：
    - 接口名称、接口地址(path)、输入参数（简要）、输出参数（简要）
    """
    api_list = []
    paths = json_data.get('paths', {})
    for path, method_map in paths.items():
        for method, meta in method_map.items():
            # 父级目录取自 tags[0]
            tags = meta.get('tags', []) or []
            parent_tag = tags[0] if tags else ''
            # 接口名称（summary）
            name = meta.get('summary', '') or ''
            # 最终展示名：父级目录-接口名称
            display_name = f"{parent_tag}-{name}" if parent_tag else name
            
            # 输入/输出简要描述
            input_brief = _build_input_brief(meta, json_data, max_fields=8)
            output_brief = _build_output_brief(meta, json_data, max_fields=8)
            api_list.append({
                'name': display_name,
                'path': path,
                'input_brief': input_brief,
                'output_brief': output_brief,
            })
    return api_list

def render(template_path: str, context: dict, json_file_name: str):
    tpl = DocxTemplate(template_path)
    tpl.render(context)
    base = os.path.splitext(os.path.basename(json_file_name))[0]
    out_name = f"{base}_接口清单_{int(time.time())}.docx"
    tpl.save(out_name)
    print(f"接口清单已生成：{out_name}")

if __name__ == '__main__':
    # 用法：python generate_api_list.py <json_file> [template_file]
    json_file = sys.argv[1] if len(sys.argv) >= 2 else "默认模块-石长钊.swagger.json"
    template_file = sys.argv[2] if len(sys.argv) >= 3 else "temp251021.docx"

    data = load_json(json_file)
    api_list = build_api_list(data)
    ctx = {'api_list': api_list}
    render(template_file, ctx, json_file)