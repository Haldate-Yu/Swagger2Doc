#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
import time
import json
import urllib

from docxtpl import DocxTemplate
import warnings

warnings.filterwarnings("ignore")


def _resolve_def(schema, json_data):
    """
    解析引用到 definitions 的 schema。

    参数
    - schema: dict，可能包含 `$ref` 或 `originalRef` 的 schema 片段
    - json_data: dict，完整的 Swagger/OpenAPI JSON 对象

    返回
    - 如果 `schema` 是 `$ref` 或 `originalRef` 引用，返回对应的 definitions 对象（通常含 `properties`）
    - 否则直接返回原始 `schema`

    说明
    - Swagger 2.0 常见 `originalRef`（部分生成器的产物）与标准 `$ref` 都做支持
    - 出错或找不到引用目标时，兜底返回原始输入，避免中断解析流程
    """
    try:
        if isinstance(schema, dict):
            if '$ref' in schema:
                ref = urllib.parse.unquote(str.replace(schema['$ref'], '#/definitions/', ''))
                if 'definitions' in json_data and ref in json_data['definitions']:
                    return json_data['definitions'][ref]
            if 'originalRef' in schema:
                ref = schema['originalRef']
                if 'definitions' in json_data and ref in json_data['definitions']:
                    return json_data['definitions'][ref]
    except Exception:
        pass
    return schema


def _get_ref_name(schema):
    if isinstance(schema, dict):
        if '$ref' in schema:
            return urllib.parse.unquote(str.replace(schema['$ref'], '#/definitions/', ''))
        if 'originalRef' in schema:
            return schema['originalRef']
    return None


# 顶层辅助函数：展开请求体 schema（对象/数组/引用），采集字段说明
def _flatten_request(schema, json_data, parent='', visited=None, depth=0, max_depth=3):
    """
    递归展开请求体的 schema，生成字段说明列表（请求参数 p1 用）。

    - 支持：$ref、originalRef、内联对象、数组（items 为对象或原始类型）
    - 命名：对象用点号拼接，数组层级使用后缀 []，如 data.kbs[].id
    - required：按当前对象层的 required 数组判断属性是否必填
    - default：取属性上的 default 字段

    防护：
    - 循环引用检测（visited）：相同引用名不重复展开
    - 最大深度（max_depth）：避免无限嵌套
    """
    if visited is None:
        visited = set()
    results = []
    s = _resolve_def(schema, json_data)

    # 对象（含内联/解析后的 ref）
    if isinstance(s, dict) and (s.get('type') == 'object' or 'properties' in s):
        props = s.get('properties', {})
        # 当前对象层的必填字段集合
        required_names = set(s.get('required', [])) if isinstance(s.get('required', []), list) else set()
        for key, field in props.items():
            name = key if not parent else f"{parent}.{key}"
            results.append({
                'paramName': name,
                'paramType': field.get('type', ''),
                'paramDesc': field.get('description', ''),
                'paramDefault': field.get('default', ''),
                'paramRequired': key in required_names
            })

            # 子对象：可能为内联或引用
            target = field
            ref_name = _get_ref_name(field)
            target_resolved = _resolve_def(target, json_data)
            if isinstance(target_resolved, dict) and (target_resolved.get('type') == 'object' or 'properties' in target_resolved):
                if (ref_name and ref_name in visited) or depth >= max_depth:
                    pass
                else:
                    next_visited = set(visited)
                    if ref_name:
                        next_visited.add(ref_name)
                    results.extend(_flatten_request(target_resolved, json_data, name, next_visited, depth + 1, max_depth))

            # 子数组：处理 items（对象/引用/原始类型）
            if field.get('type') == 'array' and 'items' in field:
                items = field['items']
                items_ref_name = _get_ref_name(items)
                item_target = _resolve_def(items, json_data)
                if isinstance(item_target, dict) and (item_target.get('type') == 'object' or 'properties' in item_target):
                    if (items_ref_name and items_ref_name in visited) or depth >= max_depth:
                        results.append({
                            'paramName': name + '[]',
                            'paramType': items.get('type', ''),
                            'paramDesc': items.get('description', ''),
                            'paramDefault': items.get('default', ''),
                            'paramRequired': key in required_names
                        })
                    else:
                        next_visited = set(visited)
                        if items_ref_name:
                            next_visited.add(items_ref_name)
                        results.extend(_flatten_request(item_target, json_data, name + '[]', next_visited, depth + 1, max_depth))
                else:
                    results.append({
                        'paramName': name + '[]',
                        'paramType': items.get('type', ''),
                        'paramDesc': items.get('description', ''),
                        'paramDefault': items.get('default', ''),
                        'paramRequired': key in required_names
                    })

    # 顶层为数组
    elif isinstance(s, dict) and s.get('type') == 'array' and 'items' in s:
        items = s['items']
        items_ref_name = _get_ref_name(items)
        item_target = _resolve_def(items, json_data)
        if isinstance(item_target, dict) and (item_target.get('type') == 'object' or 'properties' in item_target):
            if (items_ref_name and items_ref_name in visited) or depth >= max_depth:
                results.append({
                    'paramName': parent + '[]' if parent else '[]',
                    'paramType': items.get('type', ''),
                    'paramDesc': items.get('description', ''),
                    'paramDefault': items.get('default', ''),
                    'paramRequired': False
                })
            else:
                next_visited = set(visited)
                if items_ref_name:
                    next_visited.add(items_ref_name)
                results.extend(_flatten_request(item_target, json_data, (parent + '[]') if parent else '[]', next_visited, depth + 1, max_depth))
        else:
            results.append({
                'paramName': parent + '[]' if parent else '[]',
                'paramType': items.get('type', ''),
                'paramDesc': items.get('description', ''),
                'paramDefault': items.get('default', ''),
                'paramRequired': False
            })
    else:
        if parent:
            results.append({
                'paramName': parent,
                'paramType': s.get('type', '') if isinstance(s, dict) else '',
                'paramDesc': s.get('description', '') if isinstance(s, dict) else '',
                'paramDefault': s.get('default', '') if isinstance(s, dict) else '',
                'paramRequired': False
            })
    return results

def _flatten_response(schema, json_data, parent='', visited=None, depth=0, max_depth=3):
    if visited is None:
        visited = set()
    results = []
    s = _resolve_def(schema, json_data)

    if isinstance(s, dict) and (s.get('type') == 'object' or 'properties' in s):
        props = s.get('properties', {})
        for key, field in props.items():
            name = key if not parent else f"{parent}.{key}"
            results.append({
                'paramName': name,
                'paramType': field.get('type', ''),
                'paramDesc': field.get('description', ''),
                'paramDefault': '',
                'paramRequired': False
            })

            # 子对象展开，加入循环检测与深度限制
            target = field
            ref_name = _get_ref_name(field)
            target_resolved = _resolve_def(target, json_data)
            if isinstance(target_resolved, dict) and (target_resolved.get('type') == 'object' or 'properties' in target_resolved):
                if (ref_name and ref_name in visited) or depth >= max_depth:
                    pass
                else:
                    next_visited = set(visited)
                    if ref_name:
                        next_visited.add(ref_name)
                    results.extend(_flatten_response(target_resolved, json_data, name, next_visited, depth + 1, max_depth))

            # 数组展开，加入循环检测与深度限制
            if field.get('type') == 'array' and 'items' in field:
                items = field['items']
                items_ref_name = _get_ref_name(items)
                item_target = _resolve_def(items, json_data)
                if isinstance(item_target, dict) and (item_target.get('type') == 'object' or 'properties' in item_target):
                    if (items_ref_name and items_ref_name in visited) or depth >= max_depth:
                        # 仅记录数组层，不再递归
                        results.append({
                            'paramName': name + '[]',
                            'paramType': items.get('type', ''),
                            'paramDesc': items.get('description', ''),
                            'paramDefault': '',
                            'paramRequired': False
                        })
                    else:
                        next_visited = set(visited)
                        if items_ref_name:
                            next_visited.add(items_ref_name)
                        results.extend(_flatten_response(item_target, json_data, name + '[]', next_visited, depth + 1, max_depth))
                else:
                    results.append({
                        'paramName': name + '[]',
                        'paramType': items.get('type', ''),
                        'paramDesc': items.get('description', ''),
                        'paramDefault': '',
                        'paramRequired': False
                    })

    elif isinstance(s, dict) and s.get('type') == 'array' and 'items' in s:
        items = s['items']
        items_ref_name = _get_ref_name(items)
        item_target = _resolve_def(items, json_data)
        if isinstance(item_target, dict) and (item_target.get('type') == 'object' or 'properties' in item_target):
            if (items_ref_name and items_ref_name in visited) or depth >= max_depth:
                results.append({
                    'paramName': '[]',
                    'paramType': items.get('type', ''),
                    'paramDesc': items.get('description', ''),
                    'paramDefault': '',
                    'paramRequired': False
                })
            else:
                next_visited = set(visited)
                if items_ref_name:
                    next_visited.add(items_ref_name)
                results.extend(_flatten_response(item_target, json_data, '[]', next_visited, depth + 1, max_depth))
        else:
            results.append({
                'paramName': '[]',
                'paramType': items.get('type', ''),
                'paramDesc': items.get('description', ''),
                'paramDefault': '',
                'paramRequired': False
            })

    else:
        if parent:
            results.append({
                'paramName': parent,
                'paramType': s.get('type', '') if isinstance(s, dict) else '',
                'paramDesc': s.get('description', '') if isinstance(s, dict) else '',
                'paramDefault': '',
                'paramRequired': False
            })
    return results


if __name__ == '__main__':
    fileName = "默认模块-石长钊.swagger.json"
    with open(fileName, 'r', encoding='utf8') as fp:
        json_data = json.load(fp)
    path_list = json_data['paths']
    dataList = []
    for path in path_list:
        method_list = path_list[path]
        for method in method_list:
            # 每个方法独立一个 item，避免跨方法合并导致重复
            item = {}
            item['p1'] = []
            item['r1'] = []
            item['response_example'] = ""
            item["path"] = path
            item["method"] = method
            item["tags"] = method_list[method]['tags'][0]
            item["name"] = method_list[method].get('summary', '')
            desc = method_list[method].get('description', '') or ''
            item["description"] = desc
            item["display_desc"] = desc.strip() if desc.strip() else item["name"]
            if 'description' in method_list[method].keys():
                description = method_list[method]['description']
                item["description"] = method_list[method]['description']
            # 解析请求参数：遍历每个参数，专门处理 body schema
            if 'parameters' in method_list[method].keys():
                parameters = method_list[method]['parameters']
                for requestParam in parameters:
                    # Body 参数：递归展开 schema（支持 $ref / originalRef / 内联对象 / 数组）
                    if requestParam.get('in') == 'body' and 'schema' in requestParam:
                        schema = requestParam['schema']
                        # 使用 body 参数名作为层级前缀；若为 jsonObject，则回退为 'body'
                        parent_name = requestParam.get('name', 'body')
                        if parent_name == 'jsonObject':
                            parent_name = 'body'
                        flattened = _flatten_request(schema, json_data, parent=parent_name)
                        item['p1'].extend(flattened)
                        continue

                    # 非 body 参数：按原逻辑采集简单类型
                    paramType = requestParam.get('type', '')
                    paramDesc = requestParam.get('description', '')
                    paramDefault = requestParam.get('default', '')
                    paramRequired = requestParam.get('required', False)
                    paramName = requestParam['name']
                    p = {'paramName': paramName, 'paramType': paramType, 'paramDesc': paramDesc,
                         'paramDefault': paramDefault, 'paramRequired': paramRequired}
                    item['p1'].append(p)

            # p1 去重：按字段路径唯一
            seen_req = set()
            unique_p1 = []
            for p in item['p1']:
                key = p.get('paramName', '')
                if key and key not in seen_req:
                    seen_req.add(key)
                    unique_p1.append(p)
            item['p1'] = unique_p1
            # 解析返回数据（使用递归展开 data 及其子元素）
            if 'responses' in method_list[method].keys():
                responses = method_list[method]['responses']
                if '200' in responses and 'schema' in responses['200'].keys():
                    schema_200 = responses['200']['schema']
                    for p in _flatten_response(schema_200, json_data, parent='', visited=None, depth=0, max_depth=3):
                        item['r1'].append(p)
                    # 提取返回示例
                    if 'examples' in responses['200']:
                        examples = responses['200']['examples']
                        example_obj = examples.get('application/json') or (examples[next(iter(examples))] if examples else None)
                        if example_obj is not None:
                            item['response_example'] = json.dumps(example_obj, ensure_ascii=False, indent=2)

            # r1 去重：按字段路径唯一
            seen = set()
            unique_r1 = []
            for p in item['r1']:
                key = p.get('paramName', '')
                if key and key not in seen:
                    seen.add(key)
                    unique_r1.append(p)
            item['r1'] = unique_r1

            dataList.append(item)

    # 按标签分组，便于在模板中按模块展示
    all = []
    tags = ""
    title = {}
    for item in dataList:
        if len(tags) == 0:
            title['dataList'] = []
            title['title'] = item['tags']
            title['dataList'].append(item)
            tags = item['tags']
        elif tags != item['tags']:
            all.append(title)
            title = {}
            title['dataList'] = []
            title['title'] = item['tags']
            title['dataList'].append(item)
            tags = item['tags']
        else:
            title['dataList'].append(item)
    all.append(title)
    # 渲染 Docx 模板并输出
    tpl = DocxTemplate('tempNew.docx')
    context = {"all": all}
    tpl.render(context)
    # 输出文件名：原始 JSON 文件名 + '_' + 秒级时间戳
    outFile = os.path.splitext(fileName)[0] + "_" + str(int(time.time())) + ".docx"
    tpl.save(outFile)
