# Data: sources, terms and changes

The MIT licence in this repository covers the code. The data below has its own terms.

| Data | Source | Terms | What is here |
| --- | --- | --- | --- |
| Questions, answers and report pages | [T²-RAGBench](https://huggingface.co/datasets/G4KMU/t2-ragbench), FinQA part, revision `adf7fe15`. [Paper](https://arxiv.org/abs/2506.12071) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Questions and answer keys in `questions/`, and short quotes in `results/`. The pages are downloaded when needed |
| Marked evidence, used to review the questions | [FinQA](https://github.com/czyssrs/FinQA), through [this copy](https://huggingface.co/datasets/dreamerdeo/finqa) | MIT, by the FinQA authors | The needed figures listed in `questions/*_needed_figures.csv` |
| Annual reports behind the memos | [KL3M EDGAR 10-K](https://huggingface.co/datasets/alea-institute/kl3m-data-edgar-10-k), ALEA Institute, from filings at the [SEC](https://www.sec.gov/about/webmaster-frequently-asked-questions) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Not the reports themselves: `scripts/get_reports.py` downloads them. Short quotes are in the memos |

## Changes made to T²-RAGBench

Questions were selected, some were removed, and some answers were corrected, each with a reason: `questions/*_changes.csv`. For some questions the page with the answer was taken out of the search: `questions/*_hidden_pages.csv`. The makers of the dataset have not endorsed this project or its changes.

## The company memos

They are demonstrations written by an AI system from each company's own report. No person has checked them, the ratings use thresholds chosen for this project, and they are not advice. The companies are not connected with this project.
