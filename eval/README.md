# 评测工具包

| 文件 | 干什么 |
|---|---|
| `meeting_message.md` | 今天发给组员的消息，定页码、输出格式、闸门分数 |
| `permute_bank.py` | 按固定种子打乱题库选项，生成 `permuted_bank.json`，**所有条件都用它** |
| `grade.py` | 判卷脚本：读系统输出，自动算分，生成 `report.md` / `summary.csv` / `risk_coverage.csv` |
| `adapters.py` | 读第二部分的 trace（schema_version 1），转成评测格式 |
| `run_system.py` | 调第二部分的 `run_course_question`，167 题或开放题逐题跑，存 trace |
| `corpusdb_retriever.py` | 把第一部分的 SQLite 检索接到第二部分的 Retriever 接口 |
| `grade_open.py` | 18 道开放题：自动算拒答对不对、引用对不对，生成盲评打分表 |
| `ALIGNMENT.md` | 格式怎么对齐、需要第二部分加什么、课件版本问题 |
| `make_mock.py` | 生成假数据，只用来测试判卷脚本 |
| `bank.json` | 练习题库 167 题（从 PDF 解析） |
| `permuted_bank.json` | 打乱后的题库，**所有条件都用这份** |
| `midterm.json` | 往年真题 56 题（held-out，50 道可自动判分） |
| `run_closedbook.py` | 闭卷基线脚本 |
| `parse_pdfs.py` | 从两份 PDF 生成上面的 json |
| `extra_out_of_slides.json` | 15 道课件外补充题（初稿，**需对照课件确认**） |

## 跑闭卷（现在就做）

```bash
export OPENAI_API_KEY=你的key
python run_closedbook.py permuted_bank.json closedbook.jsonl --provider openai --model gpt-4o-mini --limit 10   # 先试 10 题
python run_closedbook.py permuted_bank.json closedbook.jsonl --provider openai --model gpt-4o-mini              # 全部 167 题
python grade.py permuted_bank.json closedbook.jsonl results/
```

用 Claude 就把 `--provider` 换成 `anthropic`，key 换成 `ANTHROPIC_API_KEY`。

## 跑系统（分支合并后，在仓库根目录）

```bash
export GEMINI_API_KEY=...
python eval/run_system.py eval/permuted_bank.json runs/slide_only.jsonl --condition slide-only --retriever corpusdb --db corpus/course.db --limit 10
python eval/grade.py eval/permuted_bank.json runs/slide_only.jsonl results/

# 18 道开放题
python eval/run_system.py data/evaluation/course_path_dev_v1/questions.jsonl runs/open.jsonl --retriever corpusdb --db corpus/course.db
python eval/grade_open.py data/evaluation/course_path_dev_v1 runs/open.jsonl results/open

# 闭卷换成 Gemini（和系统同一个模型）
python eval/run_closedbook.py eval/permuted_bank.json runs/closedbook_gemini.jsonl --provider gemini --model gemini-3.5-flash-lite
```

不装后端也能测流程：`run_system.py ... --dry`（记录会标 mock）。

## 怎么用

```bash
# 1. 打乱题库（只做一次）
python permute_bank.py bank.json permuted_bank.json

# 2. 系统跑完后，把输出存成 records.jsonl，每行一条，加上 id 和 condition
python grade.py permuted_bank.json records.jsonl results/
```

## 测试脚本（假数据）

```bash
python make_mock.py
python permute_bank.py mock/mock_bank.json mock/mock_permuted.json
python grade.py mock/mock_permuted.json mock/mock_records.jsonl mock/out
```

## 还没做 / 要注意

- **闭卷基线还没跑** → `<待测>`。
- 以后统一用 `permuted_bank.json`，不再用 demo 里 `closedbook.js` 的打乱。
- 补充题需要对照 250 页课件逐题确认确实没讲。如果课件讲了，就删掉或者改成 `inSlides: true`。
- 补充题合进题库后，记得一起打乱再用。
