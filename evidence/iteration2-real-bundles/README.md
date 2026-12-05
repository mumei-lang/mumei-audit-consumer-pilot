# Iteration-2 real bundle fixtures

`round1/` is the first real-shaped iteration-2 evidence bundle accepted for consumer re-checking. It is fixture input only: canonical producer-side persistence is maintained separately in `mumei-lang/mumei-demo`; this consumer-pilot copy exists so CI can independently re-check the consumer lanes without executing producer code.

Provenance:

- source tarball sha256: `bfc6e5c0b97c2d6b1e6bd3d34ced1903c33e8bf4412a00e66702e321ce4c4cd9`
- pre-registration: [mumei-demo#608](https://github.com/mumei-lang/mumei-demo/issues/608)
- producer machinery revision: mumei-demo `f390ef8edc34aa982ebf5492b61465005f4376f5`
- frozen evaluation plan digest: `7c8a3961eb3a4748761b8cab75a136bb0a93a5a8a9251c2596e8385d26715e27`
- executor identity: mumei `0.7.3`, source commit `edc25008959581e34374a82fdf92a053106488ad`, binary sha256 `b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f`
- initial independent consumer verification: consumer-pilot `58b62bced4ef9b247e36aa91762fae2913a8ce70`; measurement lane `verified` and generation lane `verified`, both with no problems
- evidence class: `producer_declared` candidate generation in a real-shaped bundle; consumer verification covers internal consistency, schema exactness, strict artifact resolution, and digest/byte binding only — never correctness, adequacy, approval, resolution, separation, detection, semantic equivalence, actor truth, timestamp truth, access-log completeness, or uniform-blind truth

Do not edit files inside `round1/` unless replacing the entire fixture through a reviewed update; the bundle is evidence bytes, not source material.

`round2/` is the amended second real-shaped iteration-2 evidence bundle accepted for consumer re-checking. The files pinned by its `PINNED_SOURCE.json` are fixture input only; canonical producer-side persistence is maintained separately in `mumei-lang/mumei-demo`. `round2/consumer_verification/` is an additive consumer-side metadata overlay holding the initial independent verification results and digest/provenance record; it is not part of the producer bundle byte set.

Round-2 provenance:

- source tarball sha256: `8b6ed8b3a4cd802327defe7c8125ce0f458bfb2d64d6df5242a4e997ef34eb93`
- pre-registration: [mumei-demo#621](https://github.com/mumei-lang/mumei-demo/issues/621)
- producer machinery revision: mumei-demo `b3584cb7f30d663e596020c39f1681090656db3f`
- witness-completion manufacturing revision: mumei-demo `53fa2d9d015d00f1fc0609c843c30b6fe6e48a97` (data-only witness completion; scripts byte-identical to the producer machinery revision)
- frozen evaluation plan digest: `839d8be18f5caab01055bf6a332aff16de7c85616d0107a87a626c95dad963e9`
- initial independent consumer verification: measurement lane `verified` and generation lane `verified`, both with no problems, after the first round-2 bundle was superseded for producer-reference and witness-provenance defects
- evidence class: `producer_declared` candidate generation in a real-shaped bundle; consumer verification covers internal consistency, schema exactness, strict artifact resolution, and digest/byte binding only — never correctness, adequacy, approval, resolution, separation, detection, semantic equivalence, actor truth, timestamp truth, access-log completeness, or uniform-blind truth

Do not edit files inside `round2/` except through a reviewed replacement of the entire fixture; bundle files are evidence bytes, and the consumer verification overlay is append-only verification metadata.
