# 《查拉图斯特拉如是说》批判性深度解析

[English](README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

这是一部完整的中、英、德三语尼采《查拉图斯特拉如是说》解析：以全书细读为基础，同时保留有力的反对解释、来源边界，以及文本自身对其教师和教义施加的伦理压力。

## 阅读与下载

| 版本 | 完整 Markdown | 可检索 PDF |
|---|---|---|
| 简体中文 | [完整解析](editions/zh-CN/complete-analysis.md) | [PDF](pdf/zarathustra-analysis-zh.pdf) |
| English | [Complete critical guide](editions/en/complete-analysis.md) | [PDF](pdf/zarathustra-analysis-en.pdf) |
| Deutsch | [Vollständige Tiefenlektüre](editions/de/complete-analysis.md) | [PDF](pdf/zarathustra-analyse-de.pdf) |

每个版本均覆盖序言十节、第一至第四部全部篇章、三篇综合研究、结论和五个附录。附录包括关键术语、主要争议矩阵、九十个篇章单元索引、十九处关键段落的译法比较，以及精选书目。

## 中心论题

> 查拉图斯特拉教导自我超克；但《查拉图斯特拉如是说》首先迫使这位教师超克他自己。

这是一条接受检验的主线，而不是预先保证正确的万能钥匙。本书追踪情节如何支持它、后续场景如何抵抗它，以及结尾为什么仍未证明查拉图斯特拉已经完成教师的任务。因此，查拉图斯特拉、叙述者、动物、侏儒和“更高的人”所说的话，不会被直接合并成“尼采认为”。

## 解析方法

- 优先阅读场景、说话者、行动和后果，而不是摘取名言。
- 核心判断同时保留强反对解释和适用限度。
- 只有在解释依赖字词时，才核查并短引德文原文。
- 不回避等级制、反平等、性别、残障、牺牲和后世挪用等伦理政治问题。
- 通过[论证地图](shared/argument-map.md)、[三语术语表](shared/trilingual-glossary.md)、[标题对照表](shared/heading-crosswalk.csv)、[书目](shared/bibliography.md)和[来源政策](shared/source-policy.md)保持三语同步。

英文版和德文版不是逐句回译，而是在同一冻结论证基础上的自然改写。三版保持相同的场景、论证功能、反证和来源边界，但允许各自采用自然的句法与表达。

## 来源与权利边界

本项目把尼采德文原文作为公版文本使用，并通过具名的文本与学术入口核查。公版状态可能因司法辖区而异；底层原文进入公版，也不意味着现代数字界面、校勘装置、导论或译本自动进入公版。

本项目不以任何现代已出版译本作为底本。短篇工作译文均由本项目依据德文形成；英文关键句附录另在独立重译后做了累计同文检查。受语法强约束的短句仍可能与常见英语表达趋同，但不会把现代译本无署名地纳入项目文本。现代研究仅作引用、概述或链接，并继续受其各自条款约束。详见[来源与权利政策](shared/source-policy.md)。

## 许可与署名

项目原创的评论、工作译文、术语表、论证地图、标题对照和说明文档采用 [CC BY-SA 4.0 国际许可协议](LICENSE)。该许可不覆盖项目并不拥有的第三方研究、现代版本或译本、外部网站、字体及其他材料。

建议署名：

> Pybsama，《Zarathustra Critical Guide》，v1.0.0，CC BY-SA 4.0，<https://github.com/Pybsama/zarathustra-critical-guide>。修改说明：[请描述修改]。

## AI 辅助编辑说明

研究辅助、起草、跨语言改写、来源核查、编辑、测试和 PDF 制作采用了由维护者主导的 AI 辅助工作流。Pybsama 确定范围与解释架构，选择并冻结论证，设定来源和许可边界，复核各版本，并对本次发布负责。英文版与德文版是项目版本，不自称“完全无 AI 翻译”，也不冒充商业出版社的专业译本。

## 重新生成与验证

需要 Python 3.12 或更高版本，并安装：

```bash
python3 -m pip install reportlab pypdf
```

PDF 配置默认使用 macOS 的宋体和 Times New Roman，路径位于 `/System/Library/Fonts/Supplemental/`。在其他系统上，请修改 `scripts/build_pdf.py` 中的字体路径；使用 TTC 字体时还需确认子字体索引。

```bash
python3 scripts/assemble_editions.py --root .
python3 scripts/validate_editions.py --root .
python3 -m unittest discover -s tests -v

python3 scripts/build_pdf.py --language zh-CN
python3 scripts/build_pdf.py --language en
python3 scripts/build_pdf.py --language de
python3 scripts/verify_pdfs.py --root .
```

Poppler 仅用于独立查看 PDF 元数据和抽样渲染，不是生成 PDF 的必需依赖。

## 引用与状态

[CITATION.cff](CITATION.cff) 提供机器可读引用信息。三语同步的首个版本为 **v1.0.0**，日期为 2026 年 7 月 30 日；可复现哈希记录在 [checksums.txt](checksums.txt)。
