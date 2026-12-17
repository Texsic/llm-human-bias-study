# Safety Margin Below a Code Limit: LLMs vs. University Students

Do frontier language models play it closer to a safety limit than people do? Mohammad Abu Shariha designed and ran a study where three LLMs and Penn State students made the same pressure vessel inspection decisions under the API 510 code limit, then compared how much safety margin each left.

Independent research project, ENVSE 497 (AI and Human Engineer Decision Making on Risk), Penn State, Fall 2026. Advisor: Dr. Jeremy M. Gernand. The student arm was reviewed under Penn State's exempt human-subjects process with Dr. Gernand as responsible faculty.

## What he built
- **Model-run pipeline (Python):** generates every prompt from the same source file as the student survey, calls the OpenAI, Anthropic and Google APIs, parses and validates each answer, logs every attempt and resumes after failures. Unit tested, with an offline dry-run mode.
- **Analysis (Python and R):** mixed-effects model (glmmTMB), cluster bootstrap with 10,000 resamples, hazard and pressure tests, and the figures.
- **Study and report:** pre-registered hypothesis, survey design, final report and presentation.

## Design
- **Task:** five vessels with different hazards. For each, set the next inspection interval (0.5 to 20 years) given its code maximum and a $40,000, one-week inspection cost.
- **Measure:** safety margin = 1 - (chosen interval / code maximum).
- **Students:** 18 usable respondents (90 answers), anonymous survey.
- **Models:** GPT-6.2 Astra, Claude Fable 5.2 and Gemini 4 Carbon, 30 answers per vessel each (450 total), plus 450 more with a budget-pressure sentence.

## Findings
- **Same amount of margin, different allocation.** The hypothesis that models leave less margin was not supported (difference -0.03, 95% CI -0.17 to 0.11).
- **Models scaled margin with hazard; students did not.** Vessel-to-vessel range: 0.50, 0.47 and 0.25 for the models vs. 0.15 for students.
- **Models never exceeded the limit.** 7 of 90 student answers did.
- **Models were consistent with themselves but not with each other.** For the air receiver, their average intervals ranged from 5.3 to 9.7 years.

| | Students | Claude | GPT | Gemini |
|---|---|---|---|---|
| Mean margin | 0.28 | 0.35 | 0.37 | 0.21 |
| At the limit | 33% | 20% | 0% | 37% |
| Above the limit | 8% | 0% | 0% | 0% |

![Mean safety margin by vessel and source](figures/chart_margin.png)

Full results and statistics are in the [final report](report/ENVSE497_FinalReport_AbuShariha.pdf).

## Limitations
- 18 students, below the planned 20, and few engineering majors, so the comparison is models versus novices.
- Five vessels, so hazard is not fully separable from the size of the limit.
- Stating the code maximum anchored both groups.
- One English, single-turn prompt and three model versions from November 30, 2026.

## Repository
```
code/model_runs/   prompt builder, API runner, parser, tests, model-run logs
code/analysis/     Python and R analysis, aggregate results only
figures/           charts
report/            final report, presentation, literature review, plans
```

Student survey data is not published, to protect participants. Only aggregate results are included, so the model arm can be re-run but the full analysis cannot.

## Run the model arm
```bash
cd code/model_runs
pip install -r requirements.txt pytest
python run_models.py --dry-run   # offline run against a fake model, no keys needed
python -m pytest -q test_parser.py
```
To call the real models, set `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` and `GEMINI_API_KEY` as environment variables and run `python run_models.py`.
