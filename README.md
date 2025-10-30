# swagger2doc

将 Swagger 2.0/OpenAPI JSON 生成 Word 文档（docx）。本项目包含两类输出：
- 接口清单（简略版）：聚焦接口名、地址、输入输出的简要字段
- 接口文档（详尽版）：展开嵌套对象/数组，输出请求参数与响应字段的完整清单，并可包含示例响应

## 目录结构
- `swagger2doc.py`：较早版本的接口文档生成脚本，支持基本 `$ref`/`originalRef` 展开
- `swagger2doc_new.py`：增强版接口文档生成脚本，递归展开嵌套对象/数组，分模块输出
- `generate_api_list.py`：接口清单（简略版）生成脚本
- `tempNew.docx`：接口文档模板（配合 `swagger2doc.py` / `swagger2doc_new.py`）
- `temp251021.docx`：接口清单模板（配合 `generate_api_list.py`）
- 若干 `*.swagger.json` 和输出的 `*.docx` 示例文件

## 环境要求
- Python 3.8+
- 依赖：`docxtpl`
  - 安装：`pip install docxtpl`

## 输入文件要求
- Swagger 2.0/OpenAPI JSON，需包含：
  - `paths`：接口路径与方法
  - `definitions`：引用对象定义（用于 `$ref` 或 `originalRef` 展开）
- 建议 JSON 中包含字段的 `description` 与 `type`，以便生成更清晰的说明

## 模板说明
- `tempNew.docx`：用于详尽版接口文档（请求/响应字段列表，按 `tags` 分组）
- `temp251021.docx`：用于接口清单（4列：名称、地址、输入简要、输出简要）
- 模板基于 [docxtpl](https://github.com/elapouya/python-docx-template) 语法，当前脚本已提供所需上下文数据结构，无需修改即可使用

## 使用方式

### 1) 生成接口清单（简略版）
脚本：`generate_api_list.py`  
功能：为每个接口生成 4 列信息（名称、地址、输入简要、输出简要）。对请求体与响应的 `$ref`/`originalRef` 进行解析，优先聚焦 `data` 节点；输入/输出字段最多展示 8 项（可在脚本中调整）。

- 基本用法：`python generate_api_list.py <json_file> [template_file]`
- 示例：
  - 使用默认模板：`python generate_api_list.py 默认模块-石长钊.swagger.json`
  - 指定清单模板：`python generate_api_list.py 默认模块-石长钊.swagger.json temp251021.docx`
- 输出文件名：`<原JSON文件名>_接口清单_<时间戳>.docx`
- 模板上下文：
  - `api_list`: 列表，每项包含：
    - `name`：展示名（`tags[0]-summary`）
    - `path`：接口地址
    - `input_brief`：输入参数简要说明
    - `output_brief`：输出参数简要说明

### 2) 生成接口文档（详尽版，增强）
脚本：`swagger2doc_new.py`  
功能：对请求体与响应进行“递归展开”，支持嵌套对象、数组（以 `[]` 标记），并尝试提取 `responses[200].examples` 中的示例 JSON。按 `tags` 分组渲染文档。

- 当前默认 JSON 文件：`默认模块-石长钊.swagger.json`（可在脚本顶部变量 `fileName` 处修改）
- 运行：`python swagger2doc_new.py`
- 输出文件名：`<原JSON文件名>_<时间戳>.docx`
- 主要特性：
  - `$ref` 与 `originalRef` 统一解析，并防循环引用
  - 字段命名以点号拼接层级；数组以 `[]` 结尾，如：`data.kbs[].id`
  - 请求字段 `required` 来源于当前对象层的 `required` 列表
  - 响应字段不标注 `required`，但完整展开结构
  - 请求与响应字段会去重（按字段路径）
- 模板上下文：
  - `all`: 列表，每项为一个模块（按 `tags`）
    - `title`：模块名
    - `dataList`：该模块内的接口项，每项包含：
      - `path`、`method`、`tags`、`name`、`description`、`display_desc`
      - `p1`：请求参数字段列表（含 `paramName`、`paramType`、`paramDesc`、`paramDefault`、`paramRequired`）
      - `r1`：响应参数字段列表（同结构）
      - `response_example`：示例响应（若存在）

### 3) 生成接口文档（基础版）
脚本：`swagger2doc.py`  
功能：基础版文档生成，仅处理较为简单的 `$ref`/`originalRef` 展开逻辑；每个 `path` 汇总 `method` 内的内容（注意：同一路径多个方法时，`item["method"]` 会被覆盖，因此建议使用增强版脚本）。

- 当前默认 JSON 文件：`知识平台swagger.json`（可在脚本顶部变量 `fileName` 处修改）
- 运行：`python swagger2doc.py`
- 输出文件名：`<原JSON文件名去掉.json>.docx`
- 模板上下文与增强版类似，但请求/响应展开能力较弱

## 常见问题
- 找不到模板或报错：请确认 `tempNew.docx`、`temp251021.docx` 位于项目根目录，且具备读写权限。
- JSON 不含 `definitions`：对于 `$ref`/`originalRef`，脚本依赖 `definitions` 查找引用对象；若缺失将无法展开复杂结构。
- 多层嵌套很深：增强版脚本默认展开深度为 3 层，可在 `_flatten_request/_flatten_response` 调用参数调整 `max_depth`。
- `jsonObject` 请求体名：脚本会将其归一化为 `body`，避免生成的层级前缀不一致。

## 许可
仅供内部使用；如需公开或开源分发，请自行补充许可声明。