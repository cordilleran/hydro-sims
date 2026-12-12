# hydro-sims

Small, fast models of well studied rivers, built to learn how rivers work by trying things.

Each folder is one project: a place, a question, and a model that runs in seconds or minutes on one computer. Each has its own README with its method, its limits, and how to run it.

| Project | River | Question | Model |
|---|---|---|---|
| [**How Boothman's Oxbow fills**](boothmans-oxbow/) | Kettle River, Grand Forks, BC | At what flow does the river reach an old meander, and how often? | HAND (height above nearest drainage), with a simulated gauge |

[![The oxbow filling as the river rises](boothmans-oxbow/outputs/oxbow_filling.gif)](boothmans-oxbow/)

## What small models are for

Engineering models set the levels for flood maps and dike design. They take far longer to build and to run, and nothing here replaces them.

Planners and engineers also need to ask *what if*: what if the bank were lower, the channel moved, or two hazards came together? A model that answers in seconds lets people try many versions of a question before they choose which to study properly. It works best where something firm holds it in place: a gauge, a surveyed level, a dated photo, a calibrated model, or someone who knows the site.

That is why these are well studied rivers. When a small model is wrong there, something can show it.

## How I work here

- **Start simple.** Add a process only when its absence shows.
- **Check against something independent,** and say what did not match.
- **Use public data,** kept in the repository where its licence allows, so that anyone can run the model again.
- **Say what it is not.** No model here has had an engineering review. Do not use them for design, regulation, property decisions or emergency response.

## Next

A second model of the oxbow in [SFINCS](https://github.com/Deltares/SFINCS), an open flood model from Deltares that moves water through time. HAND fills the oxbow at once; SFINCS can show how long it takes.

## Methods and licence

I set the concept and direction and Claude Code (Anthropic, Claude Opus 5.5) built the models, code and text.

Code: MIT ([`LICENSE`](LICENSE)). Figures and derived tables: CC BY 4.0. Source data keep their own terms, listed in each project.

Graham Watt
