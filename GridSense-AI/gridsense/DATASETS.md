# Datasets

## Primary: Our World in Data (OWID) energy dataset
| | |
|---|---|
| File | `data/owid-energy-data.csv` (downloaded by `scripts/fetch_data.py`) |
| Origin | https://github.com/owid/energy-data (raw CSV on `raw.githubusercontent.com`) |
| License | CC BY 4.0. Attribution: Our World in Data, compiled from Ember, the Energy Institute Statistical Review of World Energy and EIA. Check upstream licences if you redistribute. |
| Coverage | 1900 to 2025 depending on variable; electricity variables mostly from 1985. About 220 countries plus aggregates (World, continents, income groups). |
| Granularity | Annual |

### Variables used
| Variable | Unit | Notes |
|---|---|---|
| `electricity_generation`, `electricity_demand` | TWh | Demand = generation + net imports; equals generation for World |
| `*_electricity` (coal, gas, oil, nuclear, hydro, wind, solar, biofuel, other renewables) | TWh | `bio_other` = biofuel + other renewables excl. biofuel (derived) |
| `renewables_share_elec`, `fossil_share_elec`, `low_carbon_share_elec`, `*_share_elec` | % of generation | |
| `carbon_intensity_elec` | gCO2 per kWh | Direct emissions from generation, as reported |
| `per_capita_electricity` | kWh per person | |

### Derived values
- Estimated emissions (MtCO2) = carbon intensity × generation ÷ 1000. A derived estimate, not a reported figure.
- Source shares in the mix chart are computed from the eight listed sources.
- Life-cycle reference intensities (coal 820, gas 490, solar PV utility 48, hydro 24, nuclear 12, onshore wind 11 gCO2e/kWh) are IPCC AR5 WGIII Annex III medians, shown only as context.

### Limitations
- Recent years may be provisional or partial; some countries have gaps or start late.
- Annual data (about 40 points per series) limits forecast accuracy and rules out short-term grid load forecasting.
- Aggregates follow OWID's definitions; they are excluded from country rankings and the map.
- Reporting methods differ across countries and over time; carbon intensity comparisons are indicative.
- Grids under 5 TWh are excluded from rankings because their ratios are volatile.

## Fallback: synthetic sample
If the download fails and no CSV exists, `app/data_loader.py` generates six fictional countries (fixed seed). The UI shows a banner and the API reports `is_sample: true`. These numbers are not real statistics.

## Upload sample
`frontend/sample/sample_g7_energy.csv` is a subset of the OWID data (G7 countries, 2000–2024) for trying the Data Explorer.
