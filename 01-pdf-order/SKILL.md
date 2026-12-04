---
name: pdf-order
description: "Recover reading order and page coordinates from scientific PDFs. Use for multi-column articles, cross-column blocks, visible evidence, or detecting pages that need OCR or manual layout verification."
---

# PDF Order · 可定位的论文版面解析

在平台环境中先读 /input/case.json 与相应的 task.md。用实际 PDF 判定任务涉及的页、元素、保真要求和 output_contract。用独立编号记录 PDF 页序及文内印刷页码。正文、公式、表格、图注、脚注和参考文献分角色记录，给每个要引用的元素保留坐标和原始文本。

## 工作流程

1. 用 Python 3.9+ 和 pdfplumber 读取文字层。运行 `python3 <skill-root>/scripts/pdf_layout.py paper.pdf --out layout.json`。平台通常从 /skills/weekly-skill 加载。依赖缺失时使用平台声明的 PDF 文本工具，取得文字坐标后按以下规则核验。优先扫描高争议的页，而非把全文一次放进上下文。
2. 根据每页的列间空白统计决定是否分栏。把跨栏标题、图表等作为版面分界，在其前后分别按左栏至右栏阅读。脚本输出逐行和逐栏坐标、跨栏分区、可能重复的页边信息、文本稀少页及列判定指标。原始 PDF 上的页内坐标原点在左上，单位是 PDF 点。先看版面图，再合并连续行成段。只有版面与语义都支持时才断开跨栏段落或连接跨页句子。
3. 对标为弱文字层或复杂版式的页使用平台声明的渲染和 OCR 工具。比较原图与识别文字，特别复核数字、希腊字母、负号、上下标、分式和表头单位。对表格显式记录表头层级、跨行跨列、列归属和空白单元格。把公式与图表当作可定位的结构元素，记录版面判断和无法辨识处。
4. 按题目交付可编辑的 Markdown/结构化产物及证据索引。保持 `case_id` 并执行原 output_contract。使用 /app/work 工作，在 /app/output 保存 result.json 与成果。标清文字层、OCR 和人工核对的差异。页脚/页眉标记仍保留在 JSON 中以供复查。

## 最小调用示例

`python3 scripts/pdf_layout.py paired-columns.pdf --out layout.json`。在一份虚构测试 PDF 中，标题横跨页面，下方两栏各三行并上下对齐。示例输出为一个 `spanning` 标题行，然后是三个 `left` 行和三个 `right` 行，每行都有页码和 bbox。跨栏图注若会改变阅读顺序应对照页图，必要时手动调整相应区块。脚本专注文字层与两栏，不做表格单元格识别、公式语义恢复或像素 OCR。
