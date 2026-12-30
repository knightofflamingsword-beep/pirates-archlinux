# Governor Package 3E — O83 farewell UTF-8 migration

**Status:** implementation prepared; pending CI and independent review.  
**Baseline:** \`c9568ddae79097c4c97fe8b5b3691ac368877ffb\`  
**Scope:** O83 only, in \`SpeakToLeader()\`.

## Source behavior preserved

O83 selects one of four original templates by the governor nation's identity:

| Nation | Original template |
|---|---|
| Spanish | \`Good Bye, @RANK @PCNAME.\n\` |
| French | \`Au revoir, @RANK @PCNAME.\n\` |
| Dutch | \`'Till next time, @RANK @PCNAME.\n\` |
| Other | \`Good day @RANK @PCNAME.\n\` |

The formatter snapshots \`RankWith(nation)\` and \`g_playerName\` once. The Russian Modern path (excluding Pirate Day) uses a typed \`TownUtf8Chain\` with RANK and validated PCNAME arguments. Its legacy callback contains only the original \`SetText\`. Non-Russian and Pirate Day builds retain direct legacy formatting.

No wrapping is performed: the original O83 did not call \`WordWrap\`, and the migrated helper does not add it.

## Side-effect boundary

The O83 helper owns formatting only. The original \`SpeakToLeader()\` farewell branch continues to own:
- the distinct daughter and alone exit animations;
- the message box at the original coordinates and timeout;
- \`StopTownDialogSounds()\`;
- resetting \`g_sceneEndsBoxWait\`;
- \`EndTownScene()\`, clearing \`GF_InTownScene\`, and \`StopMansionSounds(false)\`.

Formatting still runs for \`GOVERNOR_FAREWELL_NONE\`; that state still shows no farewell box. UTF-8 failure replays only the original legacy formatting callback and cannot repeat scene or audio effects.

## Production-linked coverage

The Governor harness invokes the real \`SpeakToLeader()\` entry point through a narrow test seam. Registered CTest scenarios cover:
- all four nation templates on the direct legacy path;
- Russian Modern formatting and injected atomic fallback;
- non-Russian and Pirate Day legacy behavior;
- NONE, ALONE and DAUGHTER farewell states, including their box and animation differences;
- zero added wrapping calls.

The source-contract test protects original templates, typed arguments, legacy replay boundaries, no-wrap behavior, scene cleanup and CTest registration.

## Validation

Run the three \`g3e_o83_*\` production scenarios and \`g3e_o83_source_contract\`, then the complete Linux/Arch build and native CTest suite. CI results are pending; this report does not claim local execution.
