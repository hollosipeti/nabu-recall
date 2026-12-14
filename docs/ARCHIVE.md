# Nabu Recall — archívum és Git-ágjegyzék

**2026. december 14-i konszolidáció.** A teljes korábbi main állapot commitja: `71276528439953de1a7a4af55ab832a4e8e22b24`. [Megőrzött archív ág](https://github.com/hollosipeti/nabu-recall/tree/archive/2026-12-14-before-cleanup) · [Pontos commit](https://github.com/hollosipeti/nabu-recall/tree/71276528439953de1a7a4af55ab832a4e8e22b24). Ez a takarítás előtti fájlokat változatlanul őrzi, a Git-előzményt nem írjuk át. A napi használatban a [README](../README.md), [ROADMAP](../ROADMAP.md), [AGENTS](../AGENTS.md) és [HISTORY](../HISTORY.md) az irányadó.

## Eredeti, teljes dokumentumok

| Dokumentum | Megőrzött eredeti |
| --- | --- |
| AGENTS.md | [AGENTS.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/AGENTS.md) |
| ROADMAP.md | [ROADMAP.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/ROADMAP.md) |
| HISTORY.md | [HISTORY.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/HISTORY.md) |
| README.md | [README.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/README.md) |
| docs/LIVE_TEST_HU.md | [docs/LIVE_TEST_HU.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/LIVE_TEST_HU.md) |
| docs/QUALITY_GATE_HU.md | [docs/QUALITY_GATE_HU.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/QUALITY_GATE_HU.md) |
| docs/proactive-design.md | [docs/proactive-design.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/proactive-design.md) |
| docs/TEST_INSTALL_HU.md | [docs/TEST_INSTALL_HU.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/TEST_INSTALL_HU.md) |
| docs/RELEASE_4_HU.md | [docs/RELEASE_4_HU.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/RELEASE_4_HU.md) |
| nabu_recall/DOCS.md | [nabu_recall/DOCS.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/DOCS.md) |
| nabu_recall/CHANGELOG.md | [nabu_recall/CHANGELOG.md](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md) |

Külön sikertelen kutatási ágak: [Hybrid](https://github.com/hollosipeti/nabu-recall/tree/7a2a067d61f423d10a2e9bca82f80f9fb29f573e), [P-04–P-07 keresési kísérletek](https://github.com/hollosipeti/nabu-recall/tree/271e797c6607431960906c97bcf5a92da9d41414). A méréseket, a kudarcokat és a QA-kódot nem kell a main futási kódjába integrálni.

## Ágjegyzék

A konszolidáció előtti 109 Git-ág neve és pontos végcommitja. A besorolás archiválási javaslat, nem bizonyítja, hogy minden történeti ág biztonságosan törölhető. A listázás idején nyitott PR-ek: #1, #2, #16, #18. A korábbi telepítő ág-engedélylistát és visszaállítási dokumentumokat is ellenőrizni kell bármilyen ágtörlés előtt. Nincs törölt ág ebben a konszolidációban; a GitHub-kapcsolat nem kínál ág-/tagtörlési vagy taglétrehozási műveletet. Történeti ref csak tartós archiválás, nyitott PR/telepítési függőség ellenőrzése után vonható ki. A `main` és a Home Assistant által használt `alpha-3.3.0-3` neve nem változtatható.

| Ág | Pontos végcommit | Státusz |
| --- | --- | --- |
| `alpha-3.0.0-baseline` | [0dc51d9e9b34](https://github.com/hollosipeti/nabu-recall/commit/0dc51d9e9b349439743ca1917913a2fc004440fb) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-3.2.0-1` | [7520dcbee1e7](https://github.com/hollosipeti/nabu-recall/commit/7520dcbee1e793bb46127a2958908daf24587678) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-3.2.0-2` | [eedbdc44ff47](https://github.com/hollosipeti/nabu-recall/commit/eedbdc44ff47f029ce8aa6f32ffa165b7747e0a9) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-3.3.0-1` | [70a7c03f7f83](https://github.com/hollosipeti/nabu-recall/commit/70a7c03f7f83219e32b17b760842166c41bd6169) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-3.3.0-2` | [3afaed837c0a](https://github.com/hollosipeti/nabu-recall/commit/3afaed837c0a5b4a17f3dce439a9ffa989ef6460) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-3.3.0-3` | [3f68634d2d66](https://github.com/hollosipeti/nabu-recall/commit/3f68634d2d6697b3d316fe484bd8d1881082c005) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `alpha-3.3.0` | [9d3a0601b03b](https://github.com/hollosipeti/nabu-recall/commit/9d3a0601b03b8de7020ef6b6ecd8afb70513a070) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-4.0.0` | [b94afe9efe67](https://github.com/hollosipeti/nabu-recall/commit/b94afe9efe67a7dec1bbf95ecf31c0a308a1fd03) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-4.0.1` | [c731bb21e0f7](https://github.com/hollosipeti/nabu-recall/commit/c731bb21e0f7328c62ca1091de042a8b764da6c3) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `alpha-baseline-2026-11-20` | [21c4cb21a879](https://github.com/hollosipeti/nabu-recall/commit/21c4cb21a879025157a3a8c63a88be8369b5630e) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `baseline-v1.0.4-2026-11-20` | [c8449e06a6af](https://github.com/hollosipeti/nabu-recall/commit/c8449e06a6af47159c6e254547c22d40e5e94e9f) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `baseline-v1.0.6-2026-11-21` | [d68d02f4bd7e](https://github.com/hollosipeti/nabu-recall/commit/d68d02f4bd7eadfbe9254c96cd9280f579c99448) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-1.1.0b1` | [d901ecada30f](https://github.com/hollosipeti/nabu-recall/commit/d901ecada30fe8e5bebbd56d2a23053e4dd2a29e) | Nyitott PR, ne töröld |
| `beta-3.1.0-1-baseline` | [1a5ce09f716a](https://github.com/hollosipeti/nabu-recall/commit/1a5ce09f716af138f0bac4e5f78ce0dc46f6e7ba) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-2-baseline` | [7c61e456e561](https://github.com/hollosipeti/nabu-recall/commit/7c61e456e561be7a4aa783076093444b1c96102a) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-3-baseline` | [0f524bf2d893](https://github.com/hollosipeti/nabu-recall/commit/0f524bf2d8934ad7850fc58a229514a84a59e3bc) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-4-baseline` | [895b069245f8](https://github.com/hollosipeti/nabu-recall/commit/895b069245f8af2b5d28c290e3ee1f37bd701599) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-5` | [c747dd40c1c5](https://github.com/hollosipeti/nabu-recall/commit/c747dd40c1c54e52a756dcc5140f29fd7721a404) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-6` | [0cd2f79b394f](https://github.com/hollosipeti/nabu-recall/commit/0cd2f79b394f89d8f24254ff3388a1d441396418) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-7` | [e566e7dd62a1](https://github.com/hollosipeti/nabu-recall/commit/e566e7dd62a1983e5161203fb05588078f515900) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-8` | [3900a43a2e32](https://github.com/hollosipeti/nabu-recall/commit/3900a43a2e323bade5850b98ed429a9c66e52c86) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `beta-3.1.0-9` | [db3dbd76853a](https://github.com/hollosipeti/nabu-recall/commit/db3dbd76853ab21a24c166cc2a483353157d3d43) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.3.0-alpha.4` | [9d3a0601b03b](https://github.com/hollosipeti/nabu-recall/commit/9d3a0601b03b8de7020ef6b6ecd8afb70513a070) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.1` | [85d996c1b19d](https://github.com/hollosipeti/nabu-recall/commit/85d996c1b19d2ddb72e19cb1e92ecc1d374f1ea3) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.2` | [23ae9568b847](https://github.com/hollosipeti/nabu-recall/commit/23ae9568b8474155bf5517c9c1a47660ffa43992) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.3` | [08a31e28d989](https://github.com/hollosipeti/nabu-recall/commit/08a31e28d989c4cc08a4691e0b7d1e52db399a2f) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.4-simple` | [a14279da3754](https://github.com/hollosipeti/nabu-recall/commit/a14279da37547bb3e6760526da3b2ec34a51cb29) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.4` | [1aa676fb97f8](https://github.com/hollosipeti/nabu-recall/commit/1aa676fb97f801ca292eb24c152b46d3be57033a) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.5` | [78ac140691fc](https://github.com/hollosipeti/nabu-recall/commit/78ac140691fc1eae9a72ae06b7e46b93627d4279) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.6` | [b31379ef8ae9](https://github.com/hollosipeti/nabu-recall/commit/b31379ef8ae9fd3970b999f4ebabc1140acf64e5) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `candidate-3.4.0-alpha.7` | [87cccfddde3a](https://github.com/hollosipeti/nabu-recall/commit/87cccfddde3a2215fdd17d8423c70f95db0e7311) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `debug-response-2026-11-20` | [2d59f3cb15a8](https://github.com/hollosipeti/nabu-recall/commit/2d59f3cb15a80ab8861e0ac2032f1c8fb21dcba8) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-2.0.3-qa` | [2078c60ad17f](https://github.com/hollosipeti/nabu-recall/commit/2078c60ad17fe4f51f68884e2d07cc655dde55f3) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-2.0.4-qa` | [022f1bd6ee56](https://github.com/hollosipeti/nabu-recall/commit/022f1bd6ee560d69294a40338b118cac86b31eb7) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-2.0.5-qa` | [dfa579b5028e](https://github.com/hollosipeti/nabu-recall/commit/dfa579b5028e3475cdbf3dcb2159b0f3186da95b) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-2.0.6-qa` | [418111725dee](https://github.com/hollosipeti/nabu-recall/commit/418111725deec580066abfb0ed2e8b00ee7e8cbc) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-3.0.0-qa` | [f9434e0f9bac](https://github.com/hollosipeti/nabu-recall/commit/f9434e0f9bac4e16c7dba75854162719eaaefc5e) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-3.0.1-qa` | [9f8fcc017ec3](https://github.com/hollosipeti/nabu-recall/commit/9f8fcc017ec3046ba6ffba53837fef92d70c0d46) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-4.1.0-contextual` | [9c3b6d3797f0](https://github.com/hollosipeti/nabu-recall/commit/9c3b6d3797f0b8c219e5674f25e045c214dc2b5c) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-4.1.0-diagnostics` | [2ed60c3770ed](https://github.com/hollosipeti/nabu-recall/commit/2ed60c3770eda43ffca5fe4ce8acf9b5ab685dc5) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-4.1.0-hybrid-search` | [7a2a067d61f4](https://github.com/hollosipeti/nabu-recall/commit/7a2a067d61f423d10a2e9bca82f80f9fb29f573e) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `dev-4.1.0-search-effort` | [271e797c6607](https://github.com/hollosipeti/nabu-recall/commit/271e797c6607431960906c97bcf5a92da9d41414) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `dev-integrated-calendar` | [7a1f1cf3f4b3](https://github.com/hollosipeti/nabu-recall/commit/7a1f1cf3f4b3eaf8f985a453cde3f30799460802) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-journal-audit-2026-11-20` | [4f0ac5d1c1b8](https://github.com/hollosipeti/nabu-recall/commit/4f0ac5d1c1b8945470b2c37797746026a1a04e76) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-maintenance-bulk-v1.0.6-2026-11-21` | [d68d02f4bd7e](https://github.com/hollosipeti/nabu-recall/commit/d68d02f4bd7eadfbe9254c96cd9280f579c99448) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-maintenance-v1.0.4-2026-11-20` | [93205da3c3e7](https://github.com/hollosipeti/nabu-recall/commit/93205da3c3e751333632741a2f72835242ec507b) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-memory-scale-100k-2026-11-20` | [5119e50f4c49](https://github.com/hollosipeti/nabu-recall/commit/5119e50f4c49b1cb4710bd2f32e6a3c99dd4a121) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-reliability-v2.0.0-2026-11-21` | [d68d02f4bd7e](https://github.com/hollosipeti/nabu-recall/commit/d68d02f4bd7eadfbe9254c96cd9280f579c99448) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `dev-repo-owned-instructions-2026-11-24` | [b93a3154bf8b](https://github.com/hollosipeti/nabu-recall/commit/b93a3154bf8b0e0f360bcfeb99d781c082b7d835) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `development-post-alpha` | [5fda078d7e1b](https://github.com/hollosipeti/nabu-recall/commit/5fda078d7e1bb0fbe164f256d7bd5f7d70a33d47) | Nyitott PR, ne töröld |
| `docs-3.4.0-storage-clarification` | [d2b713109e99](https://github.com/hollosipeti/nabu-recall/commit/d2b713109e99737fa4731fb9658979b046aa5d65) | Nyitott PR, ne töröld |
| `docs-community-readiness-20261122` | [d21ba0e04a3d](https://github.com/hollosipeti/nabu-recall/commit/d21ba0e04a3d309f42b9d7062d2985d4170cc186) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `docs-prompt-ownership-20261122` | [8091282748e8](https://github.com/hollosipeti/nabu-recall/commit/8091282748e8bd29d9fe79d3e6c2e67ad836f1fb) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `feature/journal-audit-preview` | [6e7e95aea0d4](https://github.com/hollosipeti/nabu-recall/commit/6e7e95aea0d483fcd10bb8b9d5e42a02bb07c140) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `feature-manual-journal-delete-2.0.1` | [bb7373b20641](https://github.com/hollosipeti/nabu-recall/commit/bb7373b20641e5526e2f4b616f0b16da464830b0) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `fix-brand-logo-20261122` | [5dd954fb2f0a](https://github.com/hollosipeti/nabu-recall/commit/5dd954fb2f0ad7198c28ab8cd568b8191a8ffa7a) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `fix-current-durable-priority-2026-11-24` | [4729fc9c23c4](https://github.com/hollosipeti/nabu-recall/commit/4729fc9c23c485417871b2d6ba1d78a49f376f4f) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `fix-shopping-list-memory-1.1.2` | [ddd353adcd70](https://github.com/hollosipeti/nabu-recall/commit/ddd353adcd708f6fef63a7a4016da7321a040da0) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `fix-webui-header-icon-1.1.3` | [6b356d73fb8f](https://github.com/hollosipeti/nabu-recall/commit/6b356d73fb8f80d74a3e405b5b31fcd4cd15b5eb) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `improve-memory-quality-1.1.1` | [700cfb81fcd6](https://github.com/hollosipeti/nabu-recall/commit/700cfb81fcd648ac66ebd1a33026fb20d621b71f) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `improve-memory-reliability-2026-11-21` | [95892630e0f7](https://github.com/hollosipeti/nabu-recall/commit/95892630e0f78022ba53481bfc3a4faee96ed192) | Nyitott PR, ne töröld |
| `integration-105-ha-owned-conversation-prompt` | [0124ec906250](https://github.com/hollosipeti/nabu-recall/commit/0124ec906250e3261214df70e1cecb9c1832168f) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `main` | [712765284399](https://github.com/hollosipeti/nabu-recall/commit/71276528439953de1a7a4af55ab832a4e8e22b24) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `release-1.1.0-mainline` | [5fd40b6a0d56](https://github.com/hollosipeti/nabu-recall/commit/5fd40b6a0d56509c96c9197a162fa713e752c224) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-3.2.0` | [388eb2143865](https://github.com/hollosipeti/nabu-recall/commit/388eb2143865d6482d8cedb57c503b9bb2d57be1) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-3.3.0` | [7cdb73dead76](https://github.com/hollosipeti/nabu-recall/commit/7cdb73dead76c7ea8bc86437fd0f151d9ff689e1) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-3.4.0` | [2a6e53528571](https://github.com/hollosipeti/nabu-recall/commit/2a6e5352857119d0822d407c289aa15b4f397442) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.0` | [d28ffe84b47d](https://github.com/hollosipeti/nabu-recall/commit/d28ffe84b47d33b2da32f60c02cd1abf64caac16) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.1` | [1ec07ad12039](https://github.com/hollosipeti/nabu-recall/commit/1ec07ad12039709dd5543f73d913093e24ef0791) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.2` | [624084852ea4](https://github.com/hollosipeti/nabu-recall/commit/624084852ea43a922dfbd23da909403e36bb1500) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.3` | [8bea95b0646c](https://github.com/hollosipeti/nabu-recall/commit/8bea95b0646cb771f52028e1380dd75ddf5f00d5) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.4` | [fbc4939c8ac6](https://github.com/hollosipeti/nabu-recall/commit/fbc4939c8ac60b93c3cf2e7f76678b28ecb7604a) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.5` | [bddd179e6eda](https://github.com/hollosipeti/nabu-recall/commit/bddd179e6edac01cc7ac86a1dc4c423fb17ab215) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.6` | [d0535c3050f3](https://github.com/hollosipeti/nabu-recall/commit/d0535c3050f30b61a3a921c1f90e57cbaf89ac66) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.7` | [250f3b649d06](https://github.com/hollosipeti/nabu-recall/commit/250f3b649d06b8c4439a592ba42177bb86d3885c) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `release-4.0.8` | [005caa9eb729](https://github.com/hollosipeti/nabu-recall/commit/005caa9eb7290f986eef4a6776aa7337153d1787) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `release-4.1.0` | [cf44412155f1](https://github.com/hollosipeti/nabu-recall/commit/cf44412155f112812bceb4451b638d5c7bffff1b) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `release-v2.0.0` | [4a899a8f73e3](https://github.com/hollosipeti/nabu-recall/commit/4a899a8f73e37a4fe91bf25765cfc2d0aa31c774) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2.0.2-before-2.0.3` | [2741cb16ff68](https://github.com/hollosipeti/nabu-recall/commit/2741cb16ff680575c4055ea5713aaa27baa52652) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2.0.3-before-2.0.4` | [2078c60ad17f](https://github.com/hollosipeti/nabu-recall/commit/2078c60ad17fe4f51f68884e2d07cc655dde55f3) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2.0.4-before-2.0.5` | [022f1bd6ee56](https://github.com/hollosipeti/nabu-recall/commit/022f1bd6ee560d69294a40338b118cac86b31eb7) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2.0.5-before-2.0.6` | [dfa579b5028e](https://github.com/hollosipeti/nabu-recall/commit/dfa579b5028e3475cdbf3dcb2159b0f3186da95b) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2.0.6-before-3.0.0` | [418111725dee](https://github.com/hollosipeti/nabu-recall/commit/418111725deec580066abfb0ed2e8b00ee7e8cbc) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-3.0.0-before-3.0.1` | [f9434e0f9bac](https://github.com/hollosipeti/nabu-recall/commit/f9434e0f9bac4e16c7dba75854162719eaaefc5e) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-3.0.0-before-3.2.0` | [0dc51d9e9b34](https://github.com/hollosipeti/nabu-recall/commit/0dc51d9e9b349439743ca1917913a2fc004440fb) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-3.2.0-before-3.3.0` | [550198d80bba](https://github.com/hollosipeti/nabu-recall/commit/550198d80bbafe58c4d8f5a53b263ba1b9cc1cdf) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-3.3.0-before-3.4.0` | [8ad6d51778a3](https://github.com/hollosipeti/nabu-recall/commit/8ad6d51778a3f3f717307514ff7b3bbe846709a5) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-3.4.0-before-4.0.0` | [40c277bc7ce1](https://github.com/hollosipeti/nabu-recall/commit/40c277bc7ce1535795ebaca666addcce0eacc360) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.0-before-4.0.1` | [d28ffe84b47d](https://github.com/hollosipeti/nabu-recall/commit/d28ffe84b47d33b2da32f60c02cd1abf64caac16) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.1-before-4.0.2` | [1ec07ad12039](https://github.com/hollosipeti/nabu-recall/commit/1ec07ad12039709dd5543f73d913093e24ef0791) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.2-before-4.0.3` | [624084852ea4](https://github.com/hollosipeti/nabu-recall/commit/624084852ea43a922dfbd23da909403e36bb1500) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.3-before-4.0.4` | [3e9c7d1a0ee1](https://github.com/hollosipeti/nabu-recall/commit/3e9c7d1a0ee139aaa1f7fbca6164d4f809ca7b06) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.4-before-4.0.5` | [293d7b91c681](https://github.com/hollosipeti/nabu-recall/commit/293d7b91c6817f16f14d172f9b96393885e572e5) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.5-before-4.0.6` | [9c4df81246cc](https://github.com/hollosipeti/nabu-recall/commit/9c4df81246cc884499ee8cb5a828fe6ddfd9f568) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.6-before-4.0.7` | [fca8f5b8e052](https://github.com/hollosipeti/nabu-recall/commit/fca8f5b8e052afa295d0a05ea01a2f396d9634e7) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.7-before-4.0.8` | [0392026262bb](https://github.com/hollosipeti/nabu-recall/commit/0392026262bbeb1b8a66e262521bc57ba2fbe93f) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-4.0.8-before-4.1.0` | [005caa9eb729](https://github.com/hollosipeti/nabu-recall/commit/005caa9eb7290f986eef4a6776aa7337153d1787) | Megőrzendő: aktív, kiadás, rollback vagy kísérleti bizonyíték |
| `stable-2026-11-23-before-qa-fixes` | [9c4fcb9a09e4](https://github.com/hollosipeti/nabu-recall/commit/9c4fcb9a09e47ea8b3c48b06b554cee67a7fb31e) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2026-11-24-before-memory-fixes` | [a0ec8ffa8ecd](https://github.com/hollosipeti/nabu-recall/commit/a0ec8ffa8ecdb397d3748ed44decf66cce2d3eaf) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stable-2026-11-24-before-v2` | [78410cdf87db](https://github.com/hollosipeti/nabu-recall/commit/78410cdf87dbc178a717879f0065ac07b2bf74b0) | Történeti rollback/kiadás, ellenőrzés előtt ne töröld |
| `stage-4.1.0-contextual-alpha.8` | [007df03cfd95](https://github.com/hollosipeti/nabu-recall/commit/007df03cfd9520f02d994f41091c9e1ed1db8f6d) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `stage-4.1.0-contextual-alpha.9` | [636c332f6033](https://github.com/hollosipeti/nabu-recall/commit/636c332f60336bf85cfd9f6f86cc738d1dbe99d8) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `stage-4.1.0-contextual-alpha.10` | [3f68634d2d66](https://github.com/hollosipeti/nabu-recall/commit/3f68634d2d6697b3d316fe484bd8d1881082c005) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `stage-4.1.0-diagnostics-alpha.5` | [a4f79dd4bb29](https://github.com/hollosipeti/nabu-recall/commit/a4f79dd4bb29ac123fc0105b2d8dbd9350874ab6) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `stage-4.1.0-diagnostics-alpha.7` | [e3798e621512](https://github.com/hollosipeti/nabu-recall/commit/e3798e621512ad5ff61d0a86a013a252a66a6307) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `staging-4.1.0-alpha.1` | [c96db83c9450](https://github.com/hollosipeti/nabu-recall/commit/c96db83c94508154eb02c2ada7f89135ee3d4ecc) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `staging-4.1.0-alpha.2` | [9a5e4cfd822d](https://github.com/hollosipeti/nabu-recall/commit/9a5e4cfd822d0d80299df0a494100d95cca0fc86) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `staging-4.1.0-alpha.3` | [d79ca55531d8](https://github.com/hollosipeti/nabu-recall/commit/d79ca55531d8e987434c6705e0e6c6fd6e287018) | Történeti jelölt; archiválható, függőség ellenőrzendő |
| `staging-4.1.0-alpha.4` | [c056a57afc55](https://github.com/hollosipeti/nabu-recall/commit/c056a57afc556f487f086f6ea08fa507aeb43c6f) | Történeti jelölt; archiválható, függőség ellenőrzendő |

Az archív snapshot és a takarítási dokumentációs jelölt ág a jegyzék készítésekor jött létre; nem korábbi fejlesztési ágak.

## Az aktív dokumentációból kivont képek

A két, már nem hivatkozott régi dokumentációs kép eredeti példánya változatlanul elérhető: [korábbi folyamatábra](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/Pics/folyamatabra2.png), [korábbi OpenAI képernyőkép](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/Pics/openai.png). A jelenlegi README képei és az APP/integráció ikonjai megmaradtak.
