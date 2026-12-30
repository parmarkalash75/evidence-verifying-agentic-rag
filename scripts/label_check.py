"""How much do the practice questions give away? Do they name the company and the year?"""

from ragsearch.data import load_pages, load_questions
from ragsearch.keywords import words

questions = load_questions("dev").merge(load_pages(), on="context_id", validate="many_to_one")
year = [str(int(y)) in words(q) for q, y in zip(questions.question, questions.report_year)]
# The first word of the company's name is a rough test: "Citi" for "Citigroup" counts as a miss.
company = [words(c)[0] in words(q) for q, c in zip(questions.question, questions.company_name)]
both = [a and b for a, b in zip(year, company)]
for name, hits in (("report year", year), ("company", company), ("both", both)):
    print(f"{name}: {sum(hits)} of {len(hits)} ({sum(hits) / len(hits):.0%})")
