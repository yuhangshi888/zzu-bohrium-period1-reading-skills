---
name: nanopub-ledger
description: "Extract atomic scientific claims, verify quoted evidence and export qualified assertions as four-graph Nanopublication TriG with provenance and publication metadata."
---

# Nanopub Ledger · 科研断言与出处的四图导出

读 /input/case.json、对应 task.md 和实际文献。按实验、对象、条件和结论拆分独立断言。对原文转述保留来源角色。区分观测、作者推断、综述转述和缺证据。每条断言保持方向、否定、量词、时间、样本和比较对象，不把具有条件的结果导出成无条件关系。

## 输入与执行

用 JSON 登记表记录 `sources` 和 `claims`。源记录含 `id`、`work`、`locator`、`text`，可追加源论文的 `uri`、`authors`、`year` 和 `version`。断言记录含 `id`、`statement`、`scope`、`status` 与 `evidence`。证据项包含 `source` 和最小支持片段 `quote`。当案例需要时补充 `subject`、`predicate`、`object`、`kind`、`creator_uri`、`created` 和 `license_uri`。creator 是本次整理者，文献作者在来源记录。日期可用 ISO 8601 带时区格式。

运行 `python3 <skill-root>/scripts/export.py claims.json --out nanopubs.trig --audit audit.json`（Python 3.9+ 标准库）。接受 status 为 `supported` 且原文片段可定位的断言。其余类型在审计中保留待复核，缺证据、矛盾、不能确定的情况分别记录。复核片段确实支持断言及其限定词；逐字定位不能验证语义蕴含。证据冲突时保留双方原文，不合并成一个确定事实。

每条通过的断言有独立 Head、assertion、provenance 和 pubinfo 命名图。用条件字段约束此断言，并把来源与摘录分别保存在 provenance 图。若案例要求 RDF 库可读，使用运行环境里的独立 RDF 解析器重读 TriG，核对图四元组和外部标识。生成的是可解析的本地 Nanopublication 草稿，网络发布、签名和 Trusty URI 属于另行指定的任务。结构参考 [Nanopublication Guidelines](https://nanopub.net/docs/guidelines/)。

在平台使用 /app/work 工作，将 TriG、证据台账及原 output_contract 要求的 result.json 放在 /app/output，保持原 case_id。

## 最小调用示例

虚构来源 `{"id":"s1","work":"Synthetic example","locator":"p. 2","text":"Under load A, mode B reduced latency by 2 ms."}`。示例断言 `{"id":"c1","statement":"Mode B reduced latency by 2 ms","scope":"load A","status":"supported","evidence":[{"source":"s1","quote":"Under load A, mode B reduced latency by 2 ms."}]}`。把它们分别装入 sources、claims 数组，运行上述命令，示例产物含四个 RDF 命名图，审计的 exported 为 1。
