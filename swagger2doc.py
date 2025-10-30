#!/usr/bin/env python
# -*- coding:utf-8 -*-
import json
import urllib

from docxtpl import DocxTemplate

if __name__ == '__main__':
    fileName = "知识平台swagger.json"
    with open(fileName, 'r', encoding='utf8') as fp:
        json_data = json.load(fp)
    path_list = json_data['paths']
    dataList = []
    for path in path_list:
        item = {}
        item['p1'] = []
        item['r1'] = []
        # 超链接
        item["path"] = path
        method_list = path_list[path]
        for method in method_list:
            # 名称，方法
            item["method"] = method
            item["tags"] = method_list[method]['tags'][0]
            item["name"] = method_list[method]['summary']
            # 描述
            if 'description' in method_list[method].keys():
                description = method_list[method]['description']
                item["description"] = method_list[method]['description']
            if 'parameters' in method_list[method].keys():
                # print(method_list[method]['summary'])
                parameters = method_list[method]['parameters']
                # 此处需要分两种情况处理 1直接有参数的  2配置为对象的
                if len(parameters) > 0 and "schema" in parameters[0].keys():
                    # if 'originalRef' in parameters[0]['schema'].keys():
                    if '$ref' in parameters[0]['schema'].keys():
                        paramList = json_data['definitions'][
                            urllib.parse.unquote(str.replace(parameters[0]['schema']['$ref'], '#/definitions/', ''))][
                            'properties']
                        # print(paramList['properties'])
                        for paramKey in paramList.keys():
                            paramName = ""
                            paramType = ""
                            paramDesc = ""
                            paramDefault = ""
                            paramRequired = False

                            paramName = paramKey
                            if ('type' in paramList[paramKey].keys()):
                                paramType = paramList[paramKey]['type']
                            if ('description' in paramList[paramKey].keys()):
                                paramDesc = paramList[paramKey]['description']

                            p = {'paramName': paramName, 'paramType': paramType, 'paramDesc': paramDesc,
                                 'paramDefault': paramDefault, 'paramRequired': paramRequired}
                            # print(p)
                            item['p1'].append(p)
                    else:
                        paramName = ""
                        paramType = ""
                        paramDesc = ""
                        paramDefault = ""
                        paramRequired = False

                        # type object
                        paramName = parameters[0]['name']
                        if paramName == "jsonObject":
                            break
                        if 'type' in parameters[0].keys():
                            paramType = parameters[0]['type']
                        if 'description' in parameters[0]:
                            paramDesc = parameters[0]['description']
                        if 'required' in parameters[0]:
                            paramRequired = parameters[0]['required']
                        if 'default' in parameters[0].keys():
                            paramDefault = parameters[0]['default']
                        p = {'paramName': paramName, 'paramType': paramType, 'paramDesc': paramDesc,
                             'paramDefault': paramDefault, 'paramRequired': paramRequired}
                        item['p1'].append(p)
                        # print(path)
                        # print(paramName,paramType,paramDesc,paramRequired,paramDefault)
                else:
                    for requestParam in parameters:
                        paramType = ""
                        paramDesc = ""
                        paramDefault = ""
                        paramRequired = False

                        paramName = requestParam['name']
                        if 'type' in requestParam.keys():
                            paramType = requestParam['type']
                        if 'description' in requestParam.keys():
                            paramDesc = requestParam['description']
                        if 'required' in requestParam.keys():
                            paramRequired = requestParam['required']
                        if 'default' in requestParam.keys():
                            paramDefault = requestParam['default']
                        p = {'paramName': paramName, 'paramType': paramType, 'paramDesc': paramDesc,
                             'paramDefault': paramDefault, 'paramRequired': paramRequired}
                        # print(p)
                        item['p1'].append(p)
            if 'responses' in method_list[method].keys():
                responses = method_list[method]['responses']
                if 'schema' in responses['200'].keys():
                    if 'originalRef' in responses['200']['schema'].keys():
                        # print(responses['200']['schema']['originalRef'])
                        paramList = json_data['definitions'][responses['200']['schema']['originalRef']]['properties']
                        # print(paramList)
                        for paramKey in paramList.keys():
                            # 非正常直接废弃
                            # if paramKey=="extMessage":
                            #     break
                            paramName = ""
                            paramType = ""
                            paramDesc = ""
                            paramDefault = ""
                            paramRequired = False
                            paramName = paramKey
                            if 'type' in paramList[paramKey].keys():
                                paramType = paramList[paramKey]['type']
                            if 'description' in paramList[paramKey].keys():
                                paramDesc = paramList[paramKey]['description']
                            # print(paramKey,paramType,paramDesc)
                            p = {'paramName': paramName, 'paramType': paramType, 'paramDesc': paramDesc,
                                 'paramDefault': paramDefault, 'paramRequired': paramRequired}
                            item['r1'].append(p)

        dataList.append(item)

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
    tpl = DocxTemplate('tempNew.docx')
    context = {"all": all}
    tpl.render(context)
    outFile = str.replace(fileName, '.json', '') + '.docx'
    tpl.save(outFile)
