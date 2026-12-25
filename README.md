# Railweave

**How much track does a city need?** Railweave starts with a map of where people live and designs a connected railway. It uses the same algorithm for every city, with no access to existing rail routes during design.

[Explore the solver](entry.py) · [Inspect the scores](score.json) · [Reproduce the results](#reproduce-the-results) · [Challenge rules](https://github.com/LordSecretive/beat-the-slime-mould/tree/867823f)

![Railweave’s Berlin network in red, with the reference railway in grey and the five-city practice score of 55.0](preview.png)

## Five-city benchmark

**55.0 practice score · 5 of 5 cities passed · 1,802.7 km less track in total**

In the [Beat the Slime Mould challenge](https://taskmarket.dev/tasks/0x52216b94d98feb1b9f715f4a70ddbdd8bb5fca340a26e1843a6bbb0053b20b7c), a shorter railway only earns credit if it also beats the reference network on three measures.

| Measure | What the scorer checks | Better |
| --- | --- | --- |
| Coverage | Share of residents living within 1 km of track | Higher |
| Detour | Average travel distance divided by straight-line distance between eligible population peaks | Lower |
| Cut-off risk | Share of track length where one break would disconnect eligible peaks | Lower |

For a passing city, the score is **100 × proposed track length ÷ reference track length**, capped at 150. Missing any check scores 150. **Lower scores win.** Each city has equal weight. The official slime mould baseline scored **129.5** and passed two cities.

| Practice city | Reference | Railweave | Track saved | Score ↓ |
| --- | ---: | ---: | ---: | ---: |
| Berlin | 922.2 km | 357.6 km | 564.6 km | **38.8** |
| Madrid | 710.4 km | 405.3 km | 305.1 km | **57.1** |
| Seoul | 1,100.8 km | 559.3 km | 541.5 km | **50.8** |
| Vienna | 608.6 km | 319.2 km | 289.4 km | **52.4** |
| Warsaw | 421.1 km | 319.0 km | 102.1 km | **75.8** |

<details>
<summary><strong>Compare all 15 checks</strong> · Reference → Railweave</summary>

| City | Coverage ↑ | Detour ↓ | Cut-off risk ↓ |
| --- | ---: | ---: | ---: |
| Berlin | 64.20% → 69.07% | 1.4985 → 1.3956 | 3.52% → 3.23% |
| Madrid | 73.40% → 75.09% | 1.4535 → 1.4274 | 12.81% → 1.68% |
| Seoul | 72.45% → 75.05% | 1.4220 → 1.4004 | 4.79% → 0.92% |
| Vienna | 67.99% → 68.56% | 1.5957 → 1.3951 | 27.13% → 22.15% |
| Warsaw | 50.92% → 54.51% | 1.5856 → 1.4110 | 38.53% → 22.46% |

The scorer counts peaks within 2 km of a real station. Railweave connects every peak because it does not know which ones qualify. See the [official scoring code](https://github.com/LordSecretive/beat-the-slime-mould/blob/867823f/check.py).

</details>

## How the network grows

1. **Connect the peaks.** A minimum spanning tree joins the population peaks with as little track as possible. Its weakness is that every link is a potential point of failure.
2. **Close useful loops.** The solver ranks shortcuts by how much travel they save per kilometre of new track and which vulnerable links they protect. It recalculates shortest paths after each addition.
3. **Bend lines toward residents.** A small bend can bring a neighbourhood within walking distance. The solver counts residents gained and lost on both sides and limits each bend to 2% extra length.
4. **Trim the branches.** A branch can start anywhere along an existing line. The solver projects candidate stops onto the nearest segment and ends each branch where its walking radius reaches the target area.

In Seoul, switching from existing stops to projected junctions and trimming the branches reduced track from **652.7 to 596.4 km** before further tuning.

## Reproduce the results

Use Python 3.12 and Git. Run these commands from a directory where you can place the two repositories side by side.

```bash
git clone https://github.com/rhmatzeka/railweave.git
git clone https://github.com/LordSecretive/beat-the-slime-mould.git railway-kit
git -C railway-kit checkout 867823f0b931eba8429a84e243f0974560872afa
cd railweave
python3.12 -m venv ../railweave-env
source ../railweave-env/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python ../railway-kit/score.py --run entry.py
```

The scorer writes `out/score.json`, `out/preview.png` and one network file per city. To compare against the baseline, run `python ../railway-kit/score.py --run ../railway-kit/blob.py --out baseline`.

Two local runs produced byte-identical networks for all five cities. The [unit tests](test_design.py) also check connectivity, valid coordinates and repeatability on three synthetic layouts.

### Try a single city

Save this example as `city.json` and run `python entry.py city.json network.json`. The solver runs offline and needs no scoring kit for this step.

```json
{
  "people": [[0, 0, 1200], [2, 1, 850], [4, 0, 1600], [2, 4, 980]],
  "peaks": [[0, 0], [4, 0], [2, 4]]
}
```

Each population cell contains east and north coordinates in kilometres followed by its resident count. Peaks are coordinate pairs. In `network.json`, `nodes` lists coordinates and `links` pairs their zero-based indices. For example, `[0, 2]` connects the first and third nodes. The output array `peaks` maps each input peak to its node index in the same order.

## Limits and data

The five final cities are unseen. Vienna passed coverage by just **0.57 percentage points**. Smaller cities with extensive loop lines may also outperform the solver on cut-off risk. The benchmark ignores terrain, construction costs, timetables and passenger demand.

The [official kit](https://github.com/LordSecretive/beat-the-slime-mould/tree/867823f) supplies the practice data and poster generator. Population comes from WorldPop 2020 (CC BY 4.0), railways from [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL), and the poster uses Jost (SIL Open Font License).
