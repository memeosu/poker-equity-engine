Retrieval figures come from the offline eval (84 questions, no model calls). Coach figures come from one live run of
`deepseek-flash` with thinking on at high effort, on the 40 `concept_question` items only. The full 240-item run was
left out to save credit. With 40 items, one item moves a rate by 2.5 points. There are two coach runs: v3
(prompt 81ed7952) and v3b (prompt 0c05365a). v3b adds one rule to the document-search paragraph: a cited sentence
says only what its source says, and numbers from the hand or other tools go in their own sentences without a ref.

- **Hybrid search is best at k = 3 to 5, where the coach reads.** Hybrid recall@5 is 90.5%, against 88.1% for BM25 alone
  and 72.6% for vectors alone. At k = 1, BM25 is ahead (56.0% against 50.0%): the static embedding model is small, and
  exact poker terms are matched better by words than by vectors.
- **Glossary reverse lookups are the weak spot.** Questions that describe a term without naming it (rq-082: "What do players call
  the disc that shows who is dealing?") reach only 63.6% recall@5. Every other category is at 87.5% or above.
- **Fusion can bury a hit that only one method finds.** In rq-080 the right chunk is BM25's first result, but the
  vector search does not rank it in its top 20, so after fusion it falls below k = 5. Reranking or weighting BM25 higher
  for short, term-like questions are the obvious next steps. The labels were not changed to raise the score.
- **The coach almost always cites.** 39 of 40 answers cite at least one source (3.7 citations on average). None of the
  citations had to be dropped for pointing at a ref that search_docs never returned. In 85% of answers the search results
  included a chunk labelled relevant. The judge scored the answers 4.85 out of 5, with no score below 4. No percentage in
  an answer was missing from a tool output.
- **About two thirds of citations are fully supported.** Of 148 citations checked by the judge, 64% were supported, 28%
  partly supported and 7% unsupported. Only 18% of cited answers had every citation fully supported. Read by hand, most
  partial and unsupported verdicts are sentences that mix a rule from the source with numbers from this hand ("you
  called 132 into 332, a 28.4% price [S2]"). The rule is in the source but the hand's numbers come from a tool, so the
  judge marks the citation as not covering the whole sentence. A few are real overreach: the coach cited the
  blinds article for details it does not state.
- **v3b fixes most of it.** With the rule above, supported citations rose from 64% to 77% and unsupported fell from
  7.4% to 2.7% (112 citations judged). Cited answers with every citation supported rose from 18% to 50%. Answers
  cite fewer passages (2.8 against 3.7 on average), and a larger share of them are labelled relevant (36% against 31%).
- **v3b costs little elsewhere.** The judge mean fell from 4.85 to 4.72, but most of the drop is one item (cq-026)
  where the model returned an empty reply on its first round and the coach gave its "could not finish" message. That is
  a one-off model failure, not a prompt effect; without it the mean is 4.82. Two answers cited nothing (one was that
  item), against one in v3. No percentage was left unverified in either run.
- **Cited-relevant rate is low, at 31%.** This rate counts only the chunks that were labelled relevant to the question. The
  coach often also cites neighbouring sections it used for context, such as the pot odds article when it explains a call.
  Those citations are often supported but not labelled, so this rate understates citation quality.
- **Tool use.** search_docs was called on 97.5% of the questions. One answer replied from the hand without searching,
  and the judge counted it as an over-refusal. 60% used exactly the expected tools; the rest also called review_hand or
  equity, 0.55 extra calls per answer. This costs a little but is not wrong for questions asked about a finished hand.
- **Cost.** Each 40-item run cost ¥1.36 to ¥1.70 (about $0.19 to $0.24) off-peak, including both judges. At peak rates the table shows $0.69
  per 100 questions, but the coach's own answers are only $0.12 per 100. The judges are the rest.
