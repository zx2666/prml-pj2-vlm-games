# 03 · Training methods

[英文 LaTeX 正文](role03_en.tex) · [独立预览 PDF](main.pdf) · [参考文献](references03.bib) · [训练和选模记录](../../training/main_sft/README.md)

正文按 ICLR 2025 模板约一页。表格列出四个阶段的数据量、学习率和传入下一阶段或用于评测的检查点步数。Maze refinement 的 250 是选中的步数，该轮实际训练到 1,449 步。最终两组分别从同一个检查点出发，各训练 400 步。

## 交给 04 合稿

1. 将 `role03_en.tex`、`references03.bib` 放在合稿主文件旁。使用模板自带的 `natbib`，另加载 `booktabs`。
2. 在 Methods 中接在 01 的数据构建小节后面加入 `\input{role03_en}`。正文自带 `\subsection`，无需手动编号。实验部分随后加入 `\input{role04_en}`。
3. 将两个参考文献条目并入总库，或把 `references03` 加入现有的 `\bibliography{...}` 文件列表。不要把独立预览的 `main.tex`、页眉和计数器复制到总稿。
4. 旧文件 `training/method.tex` 仅记录作业 12548。论文使用本目录的 Compact-400 方法节。04 的实验节已有选模曲线，合稿时可删减重复的选模说明。

本节使用[域内验证计数](../../training/main_sft/results/results.json)解释选模。两次官方评测的 Snake 均为 168/500，Maze 在 03 作业 16906 和 04 作业 21511 中分别为 402/504、403/504。正文中的正式测试表由 04 统一报告，避免跨批次拼接结果。

## 单独编译

从本目录运行以下命令，使用仓库中 04 的模板。输出在新建的临时目录里，不会覆盖原文件。

```bash
out=$(mktemp -d)
cp main.tex role03_en.tex references03.bib ../04_part/*.sty ../04_part/*.bst "$out/"
cd "$out"
pdflatex -halt-on-error main.tex
bibtex main
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
```
