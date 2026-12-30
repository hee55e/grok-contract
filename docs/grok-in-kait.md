# When should a Grok agent search?

**Hee Lee (이강희)** · [KAIT](https://github.com/hee55e/kait-proof) · [Run the offline example](../examples/preflight.py)

“언제 밥 한번 먹자” literally suggests a meal. In Korean it can also be a friendly goodbye. Searching restaurant listings would miss the question entirely. But ask the same assistant about events in Seoul today and an answer from memory can send someone to the wrong place.

I built **Sodam (소담)**, a Korean everyday-research assistant in KAIT, to handle both requests with one configuration: Grok 4.6 via OAuth, native web search enabled, a browser available as a fallback.

## Three checks on August 15, 2026

| Task (paraphrased) | What happened | What I checked |
| --- | --- | --- |
| Find Seoul events for Liberation Day | Grok used native search and returned dates and source links. | Did it look up time-sensitive information? |
| Interpret the invitation above | It explained the social context and offered two low-pressure replies without searching. | Did it distinguish an idiom from a scheduling task? |
| Answer a simple egg-cooking question | It answered briefly without opening a browser or searching. | Did it avoid unnecessary tools? |

These are my notes from three internal runs, not a benchmark or a public transcript. I checked tool use and the presence of dated citations, not every event listing. The runs do not establish current model availability.

## See what the runtime does

[![KAIT Studio: a processor on the graph and its code view](https://raw.githubusercontent.com/hee55e/kait-proof/master/assets/kait-studio.png)](https://github.com/hee55e/kait-proof)

- **[Watch the 136-second recording](https://raw.githubusercontent.com/hee55e/kait-proof/master/kait-demo-2026-12-11.mp4)** — follow a processor from the graph to tool bindings, then watch an agent run a test suite and report 277 passed, 16 skipped, 0 failed. This is a separate KAIT demonstration, not footage of the Grok checks.
- **[Make a gig poster and a square post](https://hee55e.github.io/kait-public/)** — edit one brief and compare two formats. The public Studio example runs locally without a model. The core runtime is private.

## What can another developer reproduce?

Tool choice only matters if the request preserves the settings the developer intended. In Python, `False == 0`. A portable client that drops both can hide a configuration error. [grok-contract](../README.md) treats them differently. From a checkout of this repository, run:

```sh
python -m examples.preflight
```

The bundled rules omit a numeric zero and reject both `false` and a nonzero penalty for the example model. [The transcript test](../tests/test_preflight_example.py) compares the real output with the README. This is local validation, not a replay of Sodam or a call to xAI.

## Next experiment

I want to publish paired Korean prompts where a few words change whether retrieval is useful. For example: “What does ‘let’s eat sometime’ mean?” versus “Which places near Seoul Station are open for dinner tonight?” For each run I would record the model, date, tool choice, elapsed time and whether the cited page supports the answer. The useful failures are different: an unnecessary search wastes a step; a missed search risks giving someone stale advice.
