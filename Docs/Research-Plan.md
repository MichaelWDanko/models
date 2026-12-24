# Seven-phase research plan

The purchase decision depends on two measurements taken together. How often can the agent independently finish a task correctly within the time available? What does it cost to run that configuration with enough memory for the rest of the workday?

Start with Hermes and Cove Mail as a concrete test of judgment, conversation and tool use. Include other everyday assistants as the study progresses. Feature development and code generation carry no weight in the primary score.

[All seven results](Research-Status.md) · [Recommendations](Recommendations.md) · [Scoring](Methodology.md) · [Existing evidence](Results/Runtime-Optimization.md)

| Phase | Question | Proposed comparison | Decision |
|---|---|---|---|
| [1. Reasoning](Phases/01-Reasoning.md) | When does thinking improve a decision? | Gemma 26B with thinking off and on within each of two runtimes | Which reasoning settings advance |
| [2. Intelligence and reliability](Phases/02-Intelligence-and-Reliability.md) | Where does the agent lose context or act incorrectly? | Unseen tasks, corrections, changed data and repeated trials | Which workflows require review |
| [3. Model selection](Phases/03-Model-Selection.md) | Which models handle those workflows best? | Common synthetic tasks, tools and time budgets across candidates | Which models merit deeper testing |
| [4. Agent orchestration](Phases/04-Agent-Orchestration.md) | Can a different sequence of decisions prevent errors? | Direct calls, classification per record and validation before acting | Which design earns its added cost |
| [5. Model size and memory](Phases/05-Model-Size-and-Memory.md) | What additional capability does more memory enable? | Precision, model size, placement, 32K–256K capacity versus use and 1,536–16,384 output allowances | Minimum working memory for each finalist |
| [6. Hardware and value](Phases/06-Hardware-and-Value.md) | Which M5 Max tier earns its premium? | Same configuration first, then the best viable setup per machine | Keep the M1 Pro or choose a Studio tier |
| [7. Real-world autonomy](Phases/07-Real-World-Autonomy.md) | Does the recommendation hold over a workday? | Single and concurrent assistants under interruptions and failures | Tasks suitable for independent use, supervision or escalation |

## Which decisions depend on earlier work?

The workload design for Phase 2, candidate shortlist for Phase 3, validation rules for Phase 4 and hardware scenarios for Phase 6 can be planned independently. Phase 1 supplies a measured control for later comparisons. If neither thinking mode helps, keep the simpler control and continue testing alternatives.

Freeze the Phase 2 scoring rules before ranking models. Use Phase 3 finalists for Phase 4. Carry the strongest combinations into the memory and price comparisons. A configuration that exceeds the M1 Pro's safe capacity can wait for suitable hardware. Phase 7 tests the proposed deployment before granting it any operational trust.

Keep one inference trial active at a time. Independent reviewers can check protocols, evidence and scoring without competing for model memory. Retain unsuccessful trials and explain any decision to skip or reorder a comparison.
