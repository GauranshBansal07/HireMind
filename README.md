# HireMind

An AI technical interviewer. Paste a job description and it runs a text interview: it picks the competencies the role needs, asks about each one, and follows up on the candidate's actual answers. The follow-ups attack the answer: they break the candidate's design with a new constraint, ask for exact numbers, or bring back something the candidate said earlier and show where it fails. At the end it writes a report for the recruiter, with quotes as evidence, and separate feedback for the candidate.

Top 10 finish at the Eightfold.AI × AI Club BITS Pilani hackathon.

## Running it

```bash
pip install -r requirements.txt
```

Put a Groq API key in `config.py` (`GROQ_API_KEY_1`). A second key in `GROQ_API_KEY_2` is optional; the app switches to it when the first hits a rate limit. Then:

```bash
streamlit run app.py
```

Paste a job description and start. The model is Llama 3.3 70B on Groq's free tier.

## How an interview runs

1. **Parse the job description.** One call pulls out the role and 3–5 competencies, each with the kind of question that tests it best (design, decision, comparison, explanation or debugging). A second call writes a depth rubric for each competency.
2. **Introduction.** The candidate introduces themselves. Their background, projects and experience level are saved, and the first question on each competency draws on a project they mentioned.
3. **Questions.** Each answer goes through three separate model calls:
   - **Evaluate.** Scores causal reasoning and evidence (absent, partial or sufficient), checks accuracy and whether the answer drifted off the question, names the main gap, and records testable claims for later.
   - **Decide.** Chooses whether to follow up or move on, and if following up, which strategy to use.
   - **Generate.** Writes one question using that strategy.
4. **Report.** For each competency: depth, confidence, the strongest piece of evidence, the main gap, and why questioning stopped. Plus the candidate's strengths and areas to work on.

The six follow-up strategies are constraint injection, contradiction test, quantification attack, failure-mode exploration, trade-off forcing, and dimension rotation (switching sub-topic when the candidate is going in circles). They're defined in `interview/strategies.py`.

## Rules the model doesn't control

A language model left to grade candidates tends to be lenient and to keep asking similar questions. So several decisions are made in plain Python, and they override the model's choice:

- **Score.** Each answer scores `0.35 × reasoning + 0.35 × evidence + 0.2 × adaptability + 0.1 × trade-offs`. A competency's score is the average across its answers.
- **When to stop on a competency:**
  - depth reached: score ≥ 0.75, no gap, and a contradiction test already passed;
  - plateau: low score with the same gap twice in a row;
  - diminishing returns: two answers in a row that only rephrase;
  - candidate strain: the answers are getting worse;
  - a soft cap at 5 questions and a hard cap at 6.
- **No early exit without a contradiction test.** The model can't skip it.
- **No repeated probes.** If the evidence is already solid, it won't ask for numbers again. If trade-offs were already tested, it picks something else.
- **Forced topic switch.** If the last two answers covered the same sub-topic, the next question must switch.

The evaluator prompt also has anti-leniency rules: an answer that sounds reasonable but doesn't explain the mechanism is rated "partial", not "sufficient".

## Project layout

```
app.py                       Streamlit UI
config.py                    API keys, model settings, probe limits
ingestion/                   Job-description parsing and competency rubrics
interview/
  loop_controller.py         Runs the interview: evaluate → decide → check → generate
  evaluator.py, strategist.py, question_generator.py, introduction.py
  strategies.py              The strategy names, in one place
guardrails/coherence_checker.py   Stops redundant or invalid follow-ups
memory/                      Candidate state and transcript, one file per session
prompts/                     System prompts for each call
report/                      Final report
tests/                       Offline tests (the model is mocked)
```

Run the tests with `python -m pytest tests -q`. They don't call the API.

## Limitations

- **It hasn't been validated.** There's no test showing it ranks strong candidates above weak ones. The next step would be scripted candidates of known quality.
- **The grading is model-dependent.** It relies on the model following the evaluation rubric; a different model would need the prompts re-tuned.
- **Text only.** It doesn't handle voice or code execution.
