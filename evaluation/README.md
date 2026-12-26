# Evaluation

Measured on 25 December 2026 in Docker on a laptop (Intel i7-9750H, 6 cores, no GPU). The scoring
rules and sample texts were finished before the first run. Complete output is in `results/`.

**Read this first.** The samples are few, short and written by an AI (Claude) for this test. They are
tidier than real documents, so expect lower scores in real use.

## Classification
20 of 21 documents were right (95%), with three samples for each of the seven types.

| Wrong answer | Predicted | Confidence | Shown to the user as |
|---|---|---|---|
| `invoice-3`, a hosting bill called "Statement of Charges" | report | 0.41 | Uncertain |

All 20 answers above the 0.50 limit were right. Each took 1.4 to 3.4 seconds while other tests were
running.

## Summaries
Ten articles of 105 to 120 words, Medium length.

| Measure | Result |
|---|---|
| Average time | 2.9 s |
| Average reduction | 58% |
| Numbers not found in the source | 0 |
| Longest accepted text (50,000 characters) | 111 s, Detailed length |
| Human ratings | Not done yet; the sheet is `ratings.md` |
| AI review, not independent | Accuracy 4.6 and clarity 3.3 of 5; main point included in 6 of 10; see `ai-review.md` |

The model mostly copies sentences from the article. It can leave out the main point: the summary of
`07-bridge` never says that the bridge is closed.

### Length in characters
The same ten articles with three limits. The number is a maximum, filled with whole sentences.

| Limit | Average used | Lowest | Highest |
|---|---|---|---|
| 100 | 84% | 68% | 99% |
| 200 | 89% | 66% | 98% |
| 400 | 96% | 86% | 100% |

None of the 30 summaries was over its limit, cut inside a sentence, or had a number that is not in the
source. With a tight limit, a chosen sentence can depend on one that was left out. A summary of
`08-phones` starts with "The other half received a printed guide."

## Smart Split
Five combined PDFs with 11 boundaries between documents.

| Measure | Result |
|---|---|
| Boundaries found | 10 of 11 |
| Wrong extra boundaries | 1 |
| PDFs split exactly right | 3 of 5 |

- **Missed:** two invoices in a row became one. This is the known limit of the method.
- **Extra:** page 2 of a research paper, with results and limitations, was labelled as a report.

## Conversion
Five small Word files were converted to PDF and back. None failed, and every word was kept.

| Feature | After Word to PDF to Word |
|---|---|
| Table with borders | Kept |
| Table without borders | Kept here, but a smaller one was lost in an earlier test |
| Image | Kept |
| Headings | Text kept, heading style lost |
| Bullet and numbered lists | Text kept, list style lost |

PowerPoint to PDF was not part of this measurement. Tests cover it with small files. Page layout, fonts, columns, headers and large files were not measured.

## Repeat it
Start the app once so that the models are downloaded, then:

```bash
docker compose build app
docker compose --profile test build integration
docker compose run --rm -v "$PWD/evaluation/results:/app/evaluation/results" integration \
  python evaluation/evaluate.py classify summarize characters split convert longest
```

This replaces the saved results. Times will differ on another computer.
