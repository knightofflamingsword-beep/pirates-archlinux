#!/usr/bin/env python3
"""Source contract for Governor O75/O76 active delivery notices."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/town/Governor.cpp").read_text(encoding="utf-8")
CMAKE = (ROOT / "linux/tests/CMakeLists.txt").read_text(encoding="utf-8")

start = SOURCE.index("// The nation's errand under way, or a new one:")
end = SOURCE.index("if (rewarded == 0 && town.escortOrAttackMission <= 0", start)
branch = SOURCE[start:end]

assert branch.count("GetShipName(shipIndex);") == 1
guard = "if (detailedType == MT_DeliverUltimatum || detailedType == MT_DeliverPeaceProposal) {"
guard_start = branch.index(guard)
guard_end = branch.index("} else {", guard_start)
for snapshot in (
    "const int shipType = (int)g_ships[shipIndex].type;",
    "const int destinationCity = g_ships[shipIndex].destinationCity;",
    "const NameRecord shipNameSnapshot = g_sTmpShipName;",
    "const NameRecord cityNameSnapshot = g_cityNames[destinationCity];",
):
    snapshot_index = branch.index(snapshot)
    assert guard_start < snapshot_index < guard_end, (
        f"{snapshot} must only be evaluated for O75/O76 mission types"
    )

assert "MT_DeliverUltimatum || detailedType == MT_DeliverPeaceProposal" in branch
assert branch.count("TownUtf8Chain text;") == 1
assert "g_textFormatter.m_language == LANGUAGE_RUSSIAN && !g_bTalkLikeAPirateDay" in branch
assert "TownUtf8Chain::Argument::ListIndex(static_cast<std::size_t>(shipType))" in branch
assert "const TownUtf8Chain::Argument shipName = TownUtf8Chain::Argument::Name(shipNameSnapshot);" in branch
assert "TownUtf8Chain::Argument::Name(cityNameSnapshot)" in branch
assert "text.Wrap(48, 0);" in branch and "text.Publish();" in branch
assert "s_governorDeliveryNoticeTestFailure" not in branch
assert "[source, shipType, shipNameSnapshot, cityNameSnapshot]" in branch
assert "g_textFormatter.SetText(source, shipType, shipNameSnapshot, cityNameSnapshot);" in branch
assert "GetShipName(" not in branch[branch.index("[source, shipType"):branch.index("text.Wrap")]
assert "ShowGovernorBox(g_hudWidth / 8, g_hudHeight / 12, MESSAGE_BOX_NO_TIMEOUT);" in branch
assert "StopTownDialogSounds();" in branch
assert 'ShowShipRouteOnMap("", shipIndex, SRK_ShipName);' in branch
assert branch.index("text.Publish();") < branch.index("ShowGovernorBox")
assert branch.index("ShowGovernorBox") < branch.index("StopTownDialogSounds")
assert branch.index("StopTownDialogSounds") < branch.index("ShowShipRouteOnMap")

# Non-target positive mission types retain the original common wrap/dialog/route postlude.
assert "else {\n            // Preserve the original common postlude" in branch
assert "WordWrap(48, 0);" in branch

marker = "# G3E O75/O76: active Governor diplomatic delivery notices."
assert marker in CMAKE
block = CMAKE[CMAKE.index(marker):]
assert "governor_o75_o76_source_contract" in block
assert "tests/test_formatter_package_3e_governor_o75_o76.py" in block
print("Governor O75/O76 delivery notice source contract: OK")
