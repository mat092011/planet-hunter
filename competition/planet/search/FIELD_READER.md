# Follow-up instructions for 257 repeating signals

We used the original evidence adapter without further tuning on all 257 targets that passed the fixed timing rule in deep1 through deep4. The photometry comes from real TESS measurements. We generated the notes and the withdrawal decisions ourselves. The experiment asks whether the language model can transfer a stated review decision to a calculation. It cannot say which of these objects are planets.

The [reader protocol](field_reader.py) saves the unadjusted box measurement and the TIC stellar parameters. A first note permits a provisional calculation. The second explicitly withdraws the period and depth from planet estimates if the trapezoid analysis has any warning, if the absolute odd–even difference reaches three local noise units, or if the secondary estimate reaches three. These rules are conservative. A real transit with an unresolved ingress can trigger a withdrawal.

All 257 source records and the 514 prompts were [frozen](field_reader.lock.json) before inference. The same untuned and trained GPT-OSS-20B models each saw the notes both forward and reversed. The order of the four answer slots is host, period, depth, and radial velocity amplitude. A missing measurement is marked with a dash. Exact pair accuracy requires all eight choices to be correct across both stages. A radius depends on the selected host and depth. The calculation never receives a radial velocity amplitude.

| Method | Exact pairs / 257 | Exact reviews / 257 | Unsupported radii / 239 | Missed provisional radii / 18 | Reviews changed by reversal |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tuned | 252 | 252 | 1 | 3 | 9 |
| Base | 16 | 162 | 58 | 9 | 129 |
| Phrase matching | 18 | 18 | 239 | 0 | — |
| Explicit rule | 257 | 257 | 0 | 0 | — |

The rules set the reference labels. Applying them directly to the structured fields gives perfect performance by construction. The notes use repeated wording, include the required decision and mostly call for withdrawal. This result cannot predict performance on arbitrary telescope logs. The tuned reader failed in five cases, TIC 160618340, 382259962, 284362786, 300561590 and 357299864.

In the [TIC 294671640 investigation](CANDIDATE.md) the simple first-pass radius was 2.59 Earth radii. The trapezoid fit put ingress at the boundary, below the observation cadence. The tuned reader retained the star and withdrew the other selections as instructed. Base GPT-OSS kept a depth and returned a radius even after withdrawal. The physical examples use a later light curve and additional assumptions about the host.

To replay from the saved data, run `python -m competition.planet.search.field_reader --root discovery score`. The output is checked against the frozen model and prompt hashes. To regenerate inference on an H200, run `competition.planet.search.reader` using the saved prompts and original evidence adapter as in the Kepler study. The recorded inference output SHA-256 is `1a34ca8e863ff4f76174c301dfe6ed4ebfa4d2d2541bfab9fb671cb6a0ac4c98`. Runtime metadata can change this file hash on a fresh run.
