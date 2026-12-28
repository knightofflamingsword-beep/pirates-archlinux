#include "quest/TreasureMaps.h"

#include <NiCamera.h>
#include <NiFrustum.h>
#include <NiMatrix3.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>

#include "audio/AudioManager.h"
#include "audio/AudioQueue.h"
#include "audio/AudioSystem.h"
#include "audio/GameAudio.h"
#include "core/Angles.h"
#include "core/Remarks.h"
#include "core/TextFormat.h"
#ifdef PIRATES_MODERN
#include "core/StringTable.h"
#include "core/Utf8FormatBuffer.h"
#include "core/Utf8FormatName.h"
#endif
#include "game/CityQueries.h"
#include "game/GameGlobals.h"
#include "game/GameState.h"
#include "game/ShipSpawn.h"
#include "input/Input.h"
#include "menu/PauseMenu.h"
#include "quest/MapFeatures.h"
#ifdef PIRATES_MODERN
#include "quest/VillainQuests.h"
#endif
#include "render/FrameRender.h"
#include "render/HudDraw.h"
#include "render/InterfaceTexture.h"
#include "render/SceneLighting.h"
#include "render/SceneModel.h"
#include "render/Sky.h"
#include "ui/FxWidgets.h"
#include "ui/MessageBox.h"
#ifdef PIRATES_MODERN
#include "ui/PadLegend.h"
#endif

// The map's area on the screen, around the screen's middle and s_treasureMapRaise above it.
static int s_treasureMapWidth = 400;
static int s_treasureMapHeight = 320;
static int s_treasureMapHalfWidth = 200;
static int s_treasureMapHalfHeight = 160;
static const int s_treasureMapRaise = 16;

static const int s_treasureMapQuestCount = sizeof(g_mapQuests) / sizeof(g_mapQuests[0]);
static const int s_treasureMapFeatureCount =
    sizeof(g_mapQuests[0].mapFeaturesXLo) / sizeof(g_mapQuests[0].mapFeaturesXLo[0]);
static const int s_treasureMapCornerCount = 4;

static bool s_bTreasureMapArtLoaded;
static SceneModelPtr s_treasureMapBackground;
// By corner: upper left, upper right, lower right, lower left (the bits of MQF_MissingNWCorner onwards).
static SceneModelPtr s_treasureMapMasks[s_treasureMapCornerCount];
// By eMapFeatureIcon.
static SceneModelPtr s_treasureMapIcons[MAP_FEATURE_ICON_COUNT];
// Never loaded: only ever released.
static SceneModelPtr s_treasureMapUnusedModel;

// The parchment and the masks are drawn at this size (percent) with their corner at the screen's corner (their
// middle is then 0.315 = s_treasureMapArtSize / 200 of their own size from it).
static const float s_treasureMapArtSize = 63.0f;
static const float s_treasureMapIconSize = 75.0f;
// The scenery's 3D path pieces (never drawn: see the feature loop) and how far apart the path's points are.
static const int s_treasureMapPathSize = 50;
static const int s_treasureMapPathFirst = 50;
static const int s_treasureMapPathMore = 100;
static const int s_treasureMapPathMost = 200;

// The map shows 10 x 10 cells around the middle of the X and the landmark.
static const int s_treasureMapCellsLow = 5;
static const int s_treasureMapCellsHigh = 4;
// When the X and the landmark are this far apart on either axis, the map is drawn around a point near the X.
static const int s_treasureMapFarApart = 9;
static const int s_treasureMapFarStepX = 3;
static const int s_treasureMapFarStepY = 2;
// A corner of the coast is water where the land count of the cell is at most this.
static const int s_treasureMapWaterLandCount = 4;
// An empty land cell with more land around it than this gets a picture of scenery, on one cell in five.
static const int s_treasureMapSceneryLandCount = 5;
static const int s_treasureMapSceneryEvery = 5;
// Below this land count a geyser is drawn as dead trees.
static const int s_treasureMapGeyserLandCount = 9;
static const int s_treasureMapSceneryKinds = 9;
static const int s_treasureMapLabelSize = 100;
static const int s_treasureMapSceneryLabelSize = 70;
static const unsigned int s_treasureMapInk = 0xff3b250e;
static const int s_treasureMapTitleY = 12;
static const int s_treasureMapNoMapRaise = 48;
static const int s_treasureMapHintBelow = 14;
#ifdef PIRATES_MODERN
static const int s_treasureMapLabelAbove = 14;  // a label moved above its feature: its gap to the feature's centre
#endif

static const int s_treasureMapPieceDraws = 5;  // / (g_difficulty + 1) pieces per call with mode 1
static const int s_treasureMapCameraDistance = 1000;
static const int s_treasureMapCameraFov = 0x2aaaaaaa;  // 2^32 / 6: 60 degrees
static const float s_treasureMapNear = 100.0f;
static const float s_treasureMapFar = 10000.0f;
static const int s_treasureMapWaitMs = 50;
static const int s_treasureMapButtonRegion = 15;
static const int s_treasureMapButtonInset = 42;
static const int s_treasureMapPageLabelSize = 67;
static const int s_treasureMapPageLabelBelow = 16;

// GetPauseMenuInput: the page is to change.
static const int s_inputPageChanged = 1;
static const int s_buttonPrevious = PAUSE_MENU_PAGE_BUTTONS;
static const int s_buttonNext = PAUSE_MENU_PAGE_BUTTONS + 1;
static const int s_regionPrevious = 0;
static const int s_regionNext = 1;

static bool CanUseTreasureMapUtf8Formatter(
    char* destination, size_t capacity)
{
#if defined(PIRATES_MODERN)
    if (g_textFormatter.m_language != LANGUAGE_RUSSIAN ||
        g_bTalkLikeAPirateDay ||
        g_textFormatter.m_output != destination ||
        g_textFormatter.m_outputSize <= 0 ||
        capacity != static_cast<size_t>(g_textFormatter.m_outputSize) ||
        g_textFormatter.m_stringTable == NULL ||
        g_textFormatter.m_stringTable != g_pStringTable) {
        return false;
    }
    return g_textFormatter.m_stringTable->IsUtf8Catalogue();
#else
    (void)destination;
    (void)capacity;
    return false;
#endif
}

// Publish a complete literal only after the UTF-8 formatter and buffer-capacity
// checks succeed. The caller owns the complete legacy SetText fallback.
static bool TrySetTreasureMapUtf8Literal(
    const char* source, char* destination, size_t capacity)
{
#if defined(PIRATES_MODERN)
    if (!CanUseTreasureMapUtf8Formatter(destination, capacity) || source == NULL) {
        return false;
    }

    Utf8Text formatted;
    return g_textFormatter.FormatUtf8Literal(source, &formatted) &&
           CopyUtf8TextToBuffer(formatted, destination, capacity);
#else
    (void)source;
    (void)destination;
    (void)capacity;
    return false;
#endif
}

// The no-map label is one logical value: translated "none" plus the original
// ASCII ellipsis. Stage both parts before publishing so a failure cannot leave
// a translated prefix in the game's shared output buffer.
static bool TrySetTreasureMapUtf8NoMapText(char* destination, size_t capacity)
{
#if defined(PIRATES_MODERN)
    if (!CanUseTreasureMapUtf8Formatter(destination, capacity)) {
        return false;
    }

    Utf8Text formatted;
    if (!g_textFormatter.FormatUtf8Literal("none", &formatted) ||
        !formatted.AppendCodePoint('.') ||
        !formatted.AppendCodePoint('.') ||
        !formatted.AppendCodePoint('.')) {
        return false;
    }

    return CopyUtf8TextToBuffer(formatted, destination, capacity);
#else
    (void)destination;
    (void)capacity;
    return false;
#endif
}

// CITYNAME is a __PER NameRecord, while DIRECTION is a __VAR list index.
// Keep those argument kinds explicit; a direction is not a numeric token.
static bool TrySetTreasureMapUtf8CityHint(
    bool missingPieces, int direction, const NameRecord& city,
    char* destination, size_t capacity)
{
#if defined(PIRATES_MODERN)
    if (!CanUseTreasureMapUtf8Formatter(destination, capacity)) {
        return false;
    }

    const auto cityArgument = Utf8FormatName::TryCreate(city);
    if (!cityArgument) {
        return false;
    }

    const char* source = missingPieces
        ? "Search in the vicinity of @CITYNAME"
        : "Search @DIRECTION of @CITYNAME";
    std::vector<Utf8FormatArgument> arguments;
    if (!missingPieces) {
        if (direction < 0) {
            return false;
        }
        arguments.push_back(Utf8FormatArgument::ListIndex(
            static_cast<std::size_t>(direction)));
    }
    arguments.push_back(*cityArgument);

    Utf8Text formatted;
    return g_textFormatter.FormatUtf8(source, arguments, &formatted) &&
           CopyUtf8TextToBuffer(formatted, destination, capacity);
#else
    (void)missingPieces;
    (void)direction;
    (void)city;
    (void)destination;
    (void)capacity;
    return false;
#endif
}

void LoadTreasureMapArt()
{
    if (s_bTreasureMapArtLoaded) {
        return;
    }
    s_bTreasureMapArtLoaded = true;
    s_treasureMapBackground =
        new SceneModel("treasureMapBG.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapMasks[0] = new SceneModel("mapMask_UL.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapMasks[1] = new SceneModel("mapMask_UR.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapMasks[2] = new SceneModel("mapMask_LR.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapMasks[3] = new SceneModel("mapMask_LL.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_NamedLandmark] = new SceneModel("treasure_map_icon_skullrock.dds", 0, g_spInterfaceRoot, 0,
                                                           0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Geyser] = new SceneModel("treasure_map_icon_geyser.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                    0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Tree] = new SceneModel("treasure_map_icon_tree.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                  0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Water] = new SceneModel("treasure_map_icon_water01.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                   0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Hill] = new SceneModel("treasure_map_icon_hill02.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                  0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Ship] = new SceneModel("treasure_map_icon_ship.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                  0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Treasure] = new SceneModel("treasure_map_icon_x.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                      0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Trees] = new SceneModel("treasure_map_icon_deadtree.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                   0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Temple] = new SceneModel("treasure_map_icon_temple.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                    0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_TotemPole] = new SceneModel("treasure_map_icon_totem.dds", 0, g_spInterfaceRoot, 0, 0, 0,
                                                       0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Building] = new SceneModel("treasure_map_icon_cabin.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                      0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_StoneHead] = new SceneModel("treasure_map_icon_templ_head.dds", 0, g_spInterfaceRoot, 0,
                                                       0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_Rock] = new SceneModel("treasure_map_icon_rockarch.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                  0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastHorizontalLower] = new SceneModel("coast_horizontalLower.dds", 0, g_spInterfaceRoot,
                                                                  0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastHorizontalUpper] = new SceneModel("coast_horizontalUpper.dds", 0, g_spInterfaceRoot,
                                                                  0, 0, 0, 0, 0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastInsideLL] = new SceneModel("coast_insideLL.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                           0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastInsideLR] = new SceneModel("coast_insideLR.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                           0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastInsideUL] = new SceneModel("coast_insideUL.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                           0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastInsideUR] = new SceneModel("coast_insideUR.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                           0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastOutsideLL] = new SceneModel("coast_outsideLL.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                            0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastOutsideLR] = new SceneModel("coast_outsideLR.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                            0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastOutsideUL] = new SceneModel("coast_outsideUL.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                            0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastOutsideUR] = new SceneModel("coast_outsideUR.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                            0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastVertLeft] = new SceneModel("coast_vertLeft.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                           0xffffffff, 0, 0, 0, 0);
    s_treasureMapIcons[MFI_CoastVertRight] = new SceneModel("coast_vertRight.dds", 0, g_spInterfaceRoot, 0, 0, 0, 0,
                                                            0xffffffff, 0, 0, 0, 0);
}

void ReleaseTreasureMapArt()
{
    if (!s_bTreasureMapArtLoaded) {
        return;
    }
    s_bTreasureMapArtLoaded = false;
    s_treasureMapBackground = NULL;
    s_treasureMapUnusedModel = NULL;
    for (int corner = 0; corner < s_treasureMapCornerCount; ++corner) {
        s_treasureMapMasks[corner] = NULL;
    }
    for (int icon = 0; icon < MAP_FEATURE_ICON_COUNT; ++icon) {
        s_treasureMapIcons[icon] = NULL;
    }
}

// The pieces missing when a quest's map is first given: all but one corner, the one towards the X from the landmark.
static int GetFirstMissingMapPieces(const MapQuest& quest)
{
    if (quest.xPosLo < quest.landmarkXPosLo[0]) {
        return MQF_MissingNWCorner | MQF_MissingNECorner | MQF_MissingSECorner;
    }
    if (quest.yPosLo > quest.landmarkYPosLo[0] - 5) {
        return MQF_MissingNWCorner | MQF_MissingSECorner | MQF_MissingSWCorner;
    }
    return MQF_MissingNWCorner | MQF_MissingNECorner | MQF_MissingSWCorner;
}

static __forceinline void DrawTreasureMapArt(SceneModel* model)
{
    if (model != NULL) {
        DrawHudModel(model, (int)(model->m_width * 0.315f), (int)(model->m_height * 0.315f), s_treasureMapArtSize, 0.0f);
    }
}

static __forceinline int GetTreasureMapScreenX(int column, int span)
{
    return g_hudWidth / 2 - s_treasureMapHalfWidth + column * s_treasureMapWidth / span;
}

static __forceinline int GetTreasureMapScreenY(int row, int span)
{
    return g_hudHeight / 2 - row * s_treasureMapHeight / span + s_treasureMapHalfHeight - s_treasureMapRaise;
}

int GiveMapPiece(eMapQuestType questType, int xPosLo, int yPosLo, int mode, bool bPlayMusic)
{
    MapQuest& quest = g_mapQuests[questType];
    if ((quest.xPosLo == 0 || quest.flags < 0) && mode != MAP_PIECE_SHOW) {
        if (mode != MAP_PIECE_START) {
            g_pendingScreenFlash = 2.0f;
            GiveMapPiece(questType, xPosLo, yPosLo, MAP_PIECE_START, false);
        }
        ChooseMapQuestSite(questType, xPosLo, yPosLo);
        if (questType == MQ_BuriedTreasure) {
            // The treasure is the top pirate's whose base is nearest the X, of those whose treasure is left.
            g_mapQuests[MQ_BuriedTreasure].topPirate = -1;
            int nearest = ANY_DISTANCE;
            for (int pirate = 1; pirate < TOP_PIRATE_COUNT; ++pirate) {
                if (g_topPirates[pirate].flags & TPF_PlayerGotTreasure) {
                    continue;
                }
                const CityStats& base = g_cityStats[g_topPirates[pirate].baseCity];
                int distance = GetRoughDistanceFromComponents(g_mapQuests[MQ_BuriedTreasure].xPosLo - base.xPosLo,
                                                              g_mapQuests[MQ_BuriedTreasure].yPosLo - base.yPosLo);
                if (distance < nearest) {
                    nearest = distance;
                    g_mapQuests[MQ_BuriedTreasure].topPirate = pirate;
                }
            }
            if (g_mapQuests[MQ_BuriedTreasure].topPirate == -1) {
                g_mapQuests[MQ_BuriedTreasure].xPosLo = 0;
                return VK_ESCAPE;
            }
        }
        if (mode == MAP_PIECE_START) {
            return VK_ESCAPE;
        }
        quest.flags = (g_difficulty > 1) * MQF_HideEvenFeatures + (MQF_HideNearestCity | MQF_HideOddFeatures | MQF_HideSearchHint);
        quest.flags = GetFirstMissingMapPieces(quest);
        mode = MAP_PIECE_SHOW;
    }

    NiFrustum saved = g_spCamera->GetViewFrustum();
    int input = 0;
    bool bShown = false;
    PushCamera(g_spMainCamera);
    bool bLoadedArt = false;
    if (!s_bTreasureMapArtLoaded) {
        bLoadedArt = true;
        LoadTreasureMapArt();
    }
    bool bLoadedFonts = false;
    if (g_fonts[2] == NULL) {
        bLoadedFonts = true;
        for (int font = 0; font < 3; ++font) {
            LoadMenuFont(font);
        }
        g_gameFlags &= ~GF_Spyglass;
    }
    SetCameraNearFar(g_spCamera, s_treasureMapNear, s_treasureMapFar);
    RefreshMapQuestFeatures();
#ifdef PIRATES_MODERN
    DismissKeys dismiss;
    // The map waits for Continue, except in the pause menu (its Treasure Maps page, whose legend stays) and for
    // MAP_PIECE_START, which does not wait.
    PadLegendScope* legend = NULL;
    if (!g_pPauseMenu->m_open && mode != MAP_PIECE_START) {
        legend = new PadLegendScope("<A> Continue");
    }
#endif

    for (;;) {
        int maxX = 0;
        int maxY = 0;
        int minX = 0xffff;
        int minY = 0xffff;
        if (mode == MAP_PIECE_GIVE && quest.flags != 0 && bShown) {
            for (int draw = 0; draw < s_treasureMapPieceDraws / (g_difficulty + 1); ++draw) {
                int missing = quest.flags & MAP_QUEST_MISSING_PIECES;
                if (missing == 0) {
                    break;
                }
                do {
                    quest.flags &= ~(MQF_MissingNWCorner << rand1(s_treasureMapCornerCount));
                } while (quest.flags == missing);
                if (missing == MAP_QUEST_MISSING_PIECES) {
                    quest.flags = GetFirstMissingMapPieces(quest);
                }
            }
        }
        int questX = quest.xPosLo;
        if (questX != 0 && g_featureMap[questX * MAP_HEIGHT + quest.yPosLo] != MFE_TreasureX) {
            g_featureMap[questX * MAP_HEIGHT + quest.yPosLo] = MFE_TreasureX;
        }
        for (int i = 0; i < s_treasureMapFeatureCount; ++i) {
            int x = quest.mapFeaturesXLo[i];
            if (x == -1) {
                continue;
            }
            if (x < minX) {
                minX = x;
            }
            if (x > maxX) {
                maxX = x;
            }
            int y = quest.mapFeaturesYLo[i];
            if (y < minY) {
                minY = y;
            }
            if (y > maxY) {
                maxY = y;
            }
            if (g_featureMap[x * MAP_HEIGHT + y] == MFE_TreasureX) {
                break;
            }
        }
        int landmarkX = quest.landmarkXPosLo[0];
        int questY = quest.yPosLo;
        int landmarkY = quest.landmarkYPosLo[0];
        if (abs(questX - landmarkX) >= s_treasureMapFarApart || abs(questY - landmarkY) >= s_treasureMapFarApart) {
            landmarkX = questX = questX - Sign(questX - landmarkX) * s_treasureMapFarStepX;
            landmarkY = questY = questY - Sign(questY - landmarkY) * s_treasureMapFarStepY;
        }
        int middleX = (questX + landmarkX) / 2;
        int middleY = (questY + landmarkY) / 2;
        minX = middleX - s_treasureMapCellsLow;
        maxX = middleX + s_treasureMapCellsHigh;
        minY = middleY - s_treasureMapCellsLow;
        maxY = middleY + s_treasureMapCellsHigh;
        int span = maxX - minX;
        // Never filled.
        SceneModelPtr unusedModels1[17];
        SceneModelPtr unusedModels2[17];
        SceneModelPtr unusedModels3[17];
        SceneModelPtr unusedModels4[17];

        for (;;) {
            if (bPlayMusic) {
                if (!GetAudioSystem().IsInitialised()) {
                    OutputSoundRemarksF(RL_Info, "The audio manager has not been properly initialized yet", 0);
                } else if (!g_audioManager.m_queueDisabled) {
                    AudioCommand command;
                    command.type = AC_PlayMusicIfIdle;
                    command.args[0] = S2D_Generic_Plunder;
                    command.args[1] = 0;
                    command.args[2] = -1;
                    command.args[3] = -1;
                    command.args[4] = -1;
                    command.args[5] = 0;
                    command.args[6] = -1;
                    command.values[0] = 1.0f;
                    command.objects[0] = NULL;
                    g_audioManager.m_queue.Post(command);
                }
            }

            // Pass 0 draws the map, pass 1 the names over it.
            for (int pass = 0; pass < 2; ++pass) {
                if (pass == 0) {
                    DrawTreasureMapArt(s_treasureMapBackground);
                    if (quest.xPosLo == 0 || quest.flags < 0) {
                        for (int corner = 0; corner < s_treasureMapCornerCount; ++corner) {
                            DrawTreasureMapArt(s_treasureMapMasks[corner]);
                        }
                        if (!TrySetTreasureMapUtf8NoMapText(g_strBuffer, sizeof(g_strBuffer))) {
                            g_textFormatter.SetText("none");
                            strcat(g_strBuffer, "...");
                        }
                        DrawHudText(g_fonts[1], g_strBuffer, g_hudWidth / 2,
                                    g_hudHeight / 2 - s_treasureMapNoMapRaise,
                                    g_hudTextSize = s_treasureMapLabelSize, 0xffffffff, HUD_ALIGN_CENTRED, -1,
                                    0);
                        break;
                    }
                }

                // The coast: a picture at each corner between four cells, by which of them are water.
                for (int x = minX; x <= maxX; ++x) {
                    // By the mask of the water cells: the coast pieces (eMapFeatureIcon - MFI_CoastHorizontalLower),
                    // two for the diagonals; -1 for none.
                    short coastPieces[16][2] = {
                        { -1, -1 }, { 4, -1 }, { 5, -1 }, { 1, -1 }, { 2, -1 }, { 10, -1 }, { 2, 5 }, { 7, -1 },
                        { 3, -1 }, { 3, 4 }, { 11, -1 }, { 6, -1 }, { 0, -1 }, { 9, -1 }, { 8, -1 }, { -1, -1 },
                    };
                    for (int y = minY + 1; y <= maxY; ++y) {
                        int water = 0;
                        if (g_landCountMap[(x - 1) * MAP_HEIGHT + y] <= s_treasureMapWaterLandCount) {
                            water = 1;
                        }
                        if (g_landCountMap[x * MAP_HEIGHT + y] <= s_treasureMapWaterLandCount) {
                            water |= 2;
                        }
                        if (g_landCountMap[(x - 1) * MAP_HEIGHT + y - 1] <= s_treasureMapWaterLandCount) {
                            water |= 4;
                        }
                        if (g_landCountMap[x * MAP_HEIGHT + y - 1] <= s_treasureMapWaterLandCount) {
                            water |= 8;
                        }
                        int screenX = GetTreasureMapScreenX(x - minX, span);
                        int screenY = GetTreasureMapScreenY(y - minY, span);
                        if (water != 0 && water < 15 && coastPieces[water][0] != -1) {
                            int leftX = GetTreasureMapScreenX(x - minX - 1, span);
                            int topY = GetTreasureMapScreenY(y - minY - 1, span);
                            if (pass != 0) {
                                continue;
                            }
                            char name[64];
                            switch (water) {
                            case 1:
                                strcpy(name, "coast_insideUL.dds");
                                break;
                            case 2:
                            case 6:
                                strcpy(name, "coast_insideUR.dds");
                                break;
                            case 3:
                                strcpy(name, "coast_horizontalUpper.dds");
                                break;
                            case 4:
                                strcpy(name, "coast_insideLL.dds");
                                break;
                            case 5:
                                strcpy(name, "coast_vertLeft.dds");
                                break;
                            case 7:
                                strcpy(name, "coast_outsideLR.dds");
                                break;
                            case 8:
                            case 9:
                                strcpy(name, "coast_insideLR.dds");
                                break;
                            case 10:
                                strcpy(name, "coast_vertRight.dds");
                                break;
                            case 11:
                                strcpy(name, "coast_outsideLL.dds");
                                break;
                            case 12:
                                strcpy(name, "coast_horizontalLower.dds");
                                break;
                            case 13:
                                strcpy(name, "coast_outsideUR.dds");
                                break;
                            case 14:
                                strcpy(name, "coast_outsideUL.dds");
                                break;
                            }
                            int width = 64;
                            int height = 64;
                            NiTexture* texture = LoadInterfaceTexture(name, 0, 0, &width, &height);
                            DrawHudQuad(texture, 0, 0, width, height, leftX - 2, screenY - 2, screenX - leftX + 4,
                                     topY - screenY + 4, 0xffffffff, 0);
                        } else if (pass != 0) {
                            continue;
                        }
                        if (water == 15 && ((x + y) & 1)) {
                            DrawHudModel(s_treasureMapIcons[MFI_Water], screenX, screenY, s_treasureMapArtSize, 0.0f);
                        }
                    }
                }

                // The features: the city nearest the landmark (i = -1), then the quest's (the landmark, the X and the
                // scenery), each with its name on pass 1.
                int lastX = -1;
                int lastY;
                for (int i = -1; i < s_treasureMapFeatureCount; ++i) {
                    int x;
                    int y;
                    if (i == -1) {
                        int city = GetClosestCityEx(quest.mapFeaturesXLo[0], quest.mapFeaturesYLo[0], -1,
                                                    ANY_DISTANCE, -1,
                                                    CF_Invisible | CF_Inland);
                        x = g_cityStats[city].xPosLo;
                        y = g_cityStats[city].yPosLo;
                        if (quest.flags & MQF_HideNearestCity) {
                            continue;
                        }
                    } else {
                        x = quest.mapFeaturesXLo[i];
                        if (x == -1) {
                            continue;
                        }
                        y = quest.mapFeaturesYLo[i];
                    }
                    if (x < minX || x > maxX || y < minY || y > maxY) {
                        continue;
                    }
                    int cell = x * MAP_HEIGHT + y;
                    if (!(quest.flags & MQF_HideOddFeatures) || !(i & 1) || g_featureMap[cell] == MFE_TreasureX) {
                        if ((quest.flags & MQF_HideEvenFeatures) && !(i & 1) && g_featureMap[cell] != MFE_TreasureX) {
                            continue;
                        }
                        if (quest.flags & MQF_HideAllFeatures) {
                            continue;
                        }
                        int event;
                        for (event = 0; event < (int)(sizeof(g_oldEventLog) / sizeof(g_oldEventLog[0])); ++event) {
                            if (g_oldEventLog[event].kind == 0 && g_oldEventLog[event].locationLo == y * MAP_WIDTH + x) {
                                break;
                            }
                        }
                        int feature = g_featureMap[cell];
                        if (feature <= 0 && g_landCountMap[cell] > s_treasureMapSceneryLandCount
                            && (y * 3 + x * 2) % s_treasureMapSceneryEvery == 0) {
                            feature = (y * 5 + x * 7) % s_treasureMapSceneryKinds + MFE_IncaTemple;
                            if (g_landCountMap[cell] < s_treasureMapGeyserLandCount && feature == MFE_Geyser) {
                                feature = MFE_DeadTrees;
                            }
                        }
                        int icon = DescribeMapFeature((eMapFeature)feature, x, y, questType);
                        int screenX = GetTreasureMapScreenX(x - minX, span);
                        int screenY = GetTreasureMapScreenY(y - minY, span);
                        if (pass == 0) {
                            DrawHudModel(s_treasureMapIcons[icon], screenX, screenY, s_treasureMapIconSize, 0.0f);
                        } else if (pass == 1 && g_strBuffer[0] != '\0') {
                            g_hudTextSize =
                                feature < MFE_IncaTemple ? s_treasureMapLabelSize : s_treasureMapSceneryLabelSize;
                            int labelY = screenY + 8 + x % 3 * 4;
#ifdef PIRATES_MODERN
                            // A label under a feature in the map's bottom row ran into the search hint below the
                            // map: such a label goes above its feature instead.
                            if (!(quest.flags & MQF_HideSearchHint)) {
                                int labelHeight = (int)GetHudTextHeight(g_fonts[2], g_strBuffer);
                                if (labelY + labelHeight > g_hudHeight - g_hudHeight / 4 + s_treasureMapHintBelow) {
                                    labelY = screenY - s_treasureMapLabelAbove - labelHeight;
                                }
                            }
#endif
                            DrawHudText(g_fonts[2], g_strBuffer, screenX, labelY,
                                        g_hudTextSize, s_treasureMapInk, HUD_ALIGN_CENTRED, -1, 0);
                        }
                    }
                    // A path from the last feature: lastX / lastY are only ever -1 or 0, so it is never long enough
                    // to be drawn.
                    if (lastX != -1 && i > 0 && !(quest.flags & MQF_HideOddFeatures)) {
                        int heading = GetHeadingFromVector(-lastX, -lastY);
                        int distance = GetRoughDistanceFromComponents(-lastX, -lastY);
                        if (pass == 0 && distance >= s_treasureMapPathFirst) {
                            float angle = HeadingToRadians(0x40000000 - heading);
                            s_treasureMapIcons[MFI_Hill]->Draw(lastX / 2, 0, lastY / 2,
                                                               MakeEulerRotation(0.0f, 0.0f, angle),
                                                               s_treasureMapPathSize, -1, 0);
                            if (distance > s_treasureMapPathMore) {
                                s_treasureMapIcons[MFI_Ship]->Draw(lastX / 3, 0, lastY / 3,
                                                                   MakeEulerRotation(0.0f, 0.0f, angle),
                                                                   s_treasureMapPathSize, -1, 0);
                                s_treasureMapIcons[MFI_Ship]->Draw(lastX * 2 / 3, 0, lastY * 2 / 3,
                                                                   MakeEulerRotation(0.0f, 0.0f, angle),
                                                                   s_treasureMapPathSize, -1, 0);
                                if (distance > s_treasureMapPathMost) {
                                    s_treasureMapIcons[MFI_Ship]->Draw(lastX / 6, 0, lastY / 6,
                                                                       MakeEulerRotation(0.0f, 0.0f, angle),
                                                                       s_treasureMapPathSize, -1, 0);
                                    s_treasureMapIcons[MFI_Ship]->Draw(lastX * 5 / 6, 0, lastY * 5 / 6,
                                                                       MakeEulerRotation(0.0f, 0.0f, angle),
                                                                       s_treasureMapPathSize, -1, 0);
                                }
                            }
                        }
                    }
                    lastX = 0;
                    lastY = 0;
                }

                if (pass == 1) {
                    int x = quest.xPosLo;
                    int y = quest.yPosLo;
                    int flags = quest.flags;
                    if (!(flags & MQF_HideSearchHint)) {
                        int city = GetClosestCity(x, y, -1, ANY_DISTANCE, CF_Invisible);
                        int direction = GetDirectionFromVector(x - g_cityStats[city].xPosLo,
                                                               y - g_cityStats[city].yPosLo);
                        if (flags & MAP_QUEST_MISSING_PIECES) {
                            if (!TrySetTreasureMapUtf8CityHint(
                                    true, 0, g_cityNames[city], g_strBuffer, sizeof(g_strBuffer))) {
                                g_textFormatter.SetText("Search in the vicinity of @CITYNAME", g_cityNames[city]);
                            }
                        } else {
                            if (!TrySetTreasureMapUtf8CityHint(
                                    false, direction, g_cityNames[city], g_strBuffer, sizeof(g_strBuffer))) {
                                g_textFormatter.SetText("Search @DIRECTION of @CITYNAME", direction, g_cityNames[city]);
                            }
                        }
                        DrawHudText(g_fonts[2], g_strBuffer, g_hudWidth / 2,
                                    g_hudHeight - g_hudHeight / 4 + s_treasureMapHintBelow,
                                    g_hudTextSize, s_treasureMapInk, HUD_ALIGN_CENTRED, -1, 0);
                    }
                    for (int corner = 0; corner < s_treasureMapCornerCount; ++corner) {
                        if (quest.xPosLo == 0 || (quest.flags & (MQF_MissingNWCorner << corner))) {
                            DrawTreasureMapArt(s_treasureMapMasks[corner]);
                        }
                    }
                    g_strBuffer[0] = '\0';
                    DescribeMapFeature(MFE_TreasureX, 0, 0, questType);
                    DrawHudText(g_fonts[1], g_strBuffer, g_hudWidth / 2, s_treasureMapTitleY,
                                g_hudTextSize = s_treasureMapLabelSize, 0xffffffff, HUD_ALIGN_CENTRED, -1, 0);
                }
            }

            int cameraHeight = SafeGetAxisAlignedDistance(0x3fffffff, s_treasureMapCameraDistance);
            PlaceCamera(-SafeGetAxisAlignedDistance(0, cameraHeight),
                         -SafeGetAxisAlignedDistance(0x40000000, cameraHeight),
                         SafeGetAxisAlignedDistance(0, s_treasureMapCameraDistance), 0, 0, 0, s_treasureMapCameraFov);
            if (mode == MAP_PIECE_GIVE && !bShown) {
                g_pendingScreenFlash = 2.0f;
            }
            if (g_pPauseMenu->m_open) {
                DrawPauseMenuBackdrop(g_pPauseMenu, true);
                if (g_pPauseMenu->m_hoveredButton == s_buttonPrevious) {
                    if (!TrySetTreasureMapUtf8Literal(
                            "Previous", g_strBuffer, sizeof(g_strBuffer))) {
                        g_textFormatter.SetText("Previous");
                    }
                    DrawHudText(NULL, g_strBuffer, g_hudWidth / 15,
                                g_hudHeight / 2 + s_treasureMapPageLabelBelow,
                                g_hudTextSize = s_treasureMapPageLabelSize, 0xffffffff, HUD_ALIGN_CENTRED, -1,
                                0);
                }
                if (g_pPauseMenu->m_hoveredButton == s_buttonNext) {
                    if (!TrySetTreasureMapUtf8Literal(
                            "Next", g_strBuffer, sizeof(g_strBuffer))) {
                        g_textFormatter.SetText("Next");
                    }
                    DrawHudText(NULL, g_strBuffer, g_hudWidth - g_hudWidth / 15,
                                g_hudHeight / 2 + s_treasureMapPageLabelBelow,
                                g_hudTextSize = s_treasureMapPageLabelSize, 0xffffffff, HUD_ALIGN_CENTRED, -1,
                                0);
                }
                input = GetPauseMenuInput(g_pPauseMenu, false);
#ifdef PIRATES_MODERN
                // Enter (the message boxes' keys) leaves the page too; the original takes only Escape and the tabs.
                if (dismiss.Accepts(input)) {
                    input = VK_ESCAPE;
                }
#endif
                if (input == INPUT_KEY_REGION + s_regionPrevious) {
                    input = INPUT_KEY_VIRTUAL + VK_LEFT;
                } else if (input == INPUT_KEY_REGION + s_regionNext) {
                    input = INPUT_KEY_VIRTUAL + VK_RIGHT;
                } else if (input != INPUT_KEY_VIRTUAL + VK_LEFT && input != s_inputPageChanged && input != VK_ESCAPE
                           && input != INPUT_KEY_VIRTUAL + VK_RIGHT) {
                    input = 0;
                }
            } else {
                g_clickRegionCount = 0;
                DrawContinueButton(g_hudHeight - s_treasureMapButtonInset, 0, g_hudWidth - s_treasureMapButtonInset,
                             s_treasureMapButtonRegion);
                RenderFrame(false, 0.0f, NULL);
            }

            if ((mode == MAP_PIECE_GIVE || mode == MAP_PIECE_START) && !bShown) {
                break;
            }
            if (mode == MAP_PIECE_START || g_pPauseMenu->m_open) {
                if (input != 0) {
                    goto done;
                }
            } else {
                Sleep(s_treasureMapWaitMs);
                input = GetRawInput(NULL);
#ifdef PIRATES_MODERN
                // Enter (the message boxes' keys) closes it too; the original takes only Escape and Continue.
                if (dismiss.Accepts(input)) {
                    input = VK_ESCAPE;
                }
                // The pad's B leaves too (it goes back everywhere, docs/features/gamepad.md D35).
                if (input == INPUT_KEY_GAMEPAD + GPAD_B) {
                    input = VK_ESCAPE;
                }
#endif
                if (input == INPUT_KEY_REGION + s_treasureMapButtonRegion || input == VK_ESCAPE
                    || input == s_inputPageChanged) {
                    goto done;
                }
            }
            if (mode == MAP_PIECE_START || g_bQuitting) {
            done:
#ifdef PIRATES_MODERN
                delete legend;
#endif
                if (bLoadedFonts) {
                    FreeMenuFonts();
                }
                PopCamera();
                if (bLoadedArt) {
                    ReleaseTreasureMapArt();
                }
                SetCameraNearFar(g_spCamera, saved.m_fNear, saved.m_fFar);
                return input;
            }
        }
        bShown = true;
    }
}

#ifdef PIRATES_MODERN
// The Quests tab (docs/features/gamepad.md D53): the map quests, then the villain quests (the HUD panel's order),
// one page each, the arrows flipping through them. An entry below the map quests' count is a map (eMapQuestType),
// the rest the villain quests (g_villainQuests' index after the maps). The page shown is remembered in the menu's
// m_treasureMap for the next time the tab opens.
static const int s_questEntryCount = s_treasureMapQuestCount + VILLAIN_QUEST_COUNT;

static bool IsQuestEntryShown(int entry)
{
    if (entry < s_treasureMapQuestCount) {
        return g_mapQuests[entry].xPosLo != 0 && g_mapQuests[entry].flags >= 0;
    }
    return g_villainQuests[entry - s_treasureMapQuestCount].type != VQ_None;
}

bool HasAnyQuest()
{
    for (int entry = 0; entry < s_questEntryCount; ++entry) {
        if (IsQuestEntryShown(entry)) {
            return true;
        }
    }
    return false;
}

int GetQuestEntryForVillainQuest(int questIndex)
{
    return s_treasureMapQuestCount + questIndex;
}

void ShowTreasureMapsPage(int quest)
{
    if (!g_pPauseMenu->m_open || g_pPauseMenu->m_buttons[s_buttonPrevious] != NULL) {
        return;
    }
    LoadTreasureMapArt();
    if (quest < 0 || quest >= s_questEntryCount) {
        quest = 0;
    }
    bool found = false;
    for (int i = 0; i < s_questEntryCount && !found; ++i) {
        int entry = (quest + i) % s_questEntryCount;
        if (IsQuestEntryShown(entry)) {
            quest = entry;
            found = true;
        }
    }
    // No quest at all: the original's empty map.
    if (!found && quest >= s_treasureMapQuestCount) {
        quest = 0;
    }
    PauseMenuButton* previous = AddPauseMenuButton(g_pPauseMenu, s_buttonPrevious, "Left", "button_leftArrow.kfm",
                                            g_hudWidth / 15, g_hudHeight / 2, -10);
    PauseMenuButton* next = AddPauseMenuButton(g_pPauseMenu, s_buttonNext, "Right", "button_rightArrow.kfm",
                                        g_hudWidth - g_hudWidth / 15, g_hudHeight / 2, -10);
    bool bPreviousEnabled = true;
    bool bNextEnabled = true;
    int input = -1;
    // The pad's legend, over the page's (menu/PauseMenu.cpp): the arrows only while there is another quest that way.
    PadLegendScope legend(NULL);
    while (input != s_inputPageChanged && !g_bQuitting) {
        g_clickRegionCount = 0;
        bool bAny = false;
        for (int before = quest - 1; before >= 0 && !bAny; --before) {
            bAny = IsQuestEntryShown(before);
        }
        if (bAny != bPreviousEnabled) {
            bPreviousEnabled = bAny;
            previous->m_animation->Play(bAny ? FXB_Normal : FXB_Disabled, 1.0f, 0, 0, 1.0f);
            previous->m_enabled = bAny;
            if (!bAny && g_pPauseMenu->m_hoveredButton == s_buttonPrevious) {
                g_pPauseMenu->m_hoveredButton = -1;
            }
        }
        if (bAny) {
            int x = g_hudWidth / 15 - 11;
            int y = g_hudHeight / 2 - 9;
            AddClickRegion(s_regionPrevious, x, y, x + 20, y + 20);
        }
        bAny = false;
        for (int after = quest + 1; after < s_questEntryCount && !bAny; ++after) {
            bAny = IsQuestEntryShown(after);
        }
        if (bAny != bNextEnabled) {
            bNextEnabled = bAny;
            next->m_animation->Play(bAny ? FXB_Normal : FXB_Disabled, 1.0f, 0, 0, 1.0f);
            next->m_enabled = bAny;
            if (!bAny && g_pPauseMenu->m_hoveredButton == s_buttonNext) {
                g_pPauseMenu->m_hoveredButton = -1;
            }
        }
        if (bAny) {
            int x = g_hudWidth - g_hudWidth / 15 - 9;
            int y = g_hudHeight / 2 - 9;
            AddClickRegion(s_regionNext, x, y, x + 20, y + 20);
        }
        legend.Set(bPreviousEnabled && bNextEnabled ? "<DPADLEFT> <DPADRIGHT> Quests   <B> Resume"
                   : bPreviousEnabled             ? "<DPADLEFT> Previous quest   <B> Resume"
                   : bNextEnabled                 ? "<DPADRIGHT> Next quest   <B> Resume"
                                                  : "<B> Resume");
        g_pPauseMenu->m_treasureMap = quest;
        if (quest < s_treasureMapQuestCount) {
            input = GiveMapPiece((eMapQuestType)quest, g_playerXPosLo, g_playerYPosLo, MAP_PIECE_SHOW, false);
        } else {
            // A villain's page: drawn without the map art (the summary's own models), which stays loaded.
            input = ShowVillainQuestPage(quest - s_treasureMapQuestCount, bPreviousEnabled, bNextEnabled);
        }
        if (input == INPUT_KEY_VIRTUAL + VK_LEFT) {
            if (bPreviousEnabled) {
                do {
                    quest = (quest + s_questEntryCount - 1) % s_questEntryCount;
                } while (!IsQuestEntryShown(quest));
            }
        } else if (input == INPUT_KEY_VIRTUAL + VK_RIGHT) {
            if (bNextEnabled) {
                do {
                    quest = (quest + 1) % s_questEntryCount;
                } while (!IsQuestEntryShown(quest));
            }
        } else if (input == VK_ESCAPE) {
            break;
        }
    }
    RemovePauseMenuButton(g_pPauseMenu, s_buttonPrevious);
    RemovePauseMenuButton(g_pPauseMenu, s_buttonNext);
    ReleaseTreasureMapArt();
}
#else
void ShowTreasureMapsPage(int quest)
{
    if (!g_pPauseMenu->m_open || g_pPauseMenu->m_buttons[s_buttonPrevious] != NULL) {
        return;
    }
    LoadTreasureMapArt();
    for (int i = 0; i < s_treasureMapQuestCount; ++i) {
        const MapQuest& shown = g_mapQuests[(quest + i) % s_treasureMapQuestCount];
        if (shown.xPosLo != 0 && shown.flags >= 0) {
            quest = (i + quest) % s_treasureMapQuestCount;
            break;
        }
    }
    PauseMenuButton* previous = AddPauseMenuButton(g_pPauseMenu, s_buttonPrevious, "Left", "button_leftArrow.kfm",
                                            g_hudWidth / 15, g_hudHeight / 2, -10);
    PauseMenuButton* next = AddPauseMenuButton(g_pPauseMenu, s_buttonNext, "Right", "button_rightArrow.kfm",
                                        g_hudWidth - g_hudWidth / 15, g_hudHeight / 2, -10);
    bool bPreviousEnabled = true;
    bool bNextEnabled = true;
    int input = -1;
#ifdef PIRATES_MODERN
    // The pad's legend, over the page's (menu/PauseMenu.cpp): the arrows only while there is another map that way.
    PadLegendScope legend(NULL);
#endif
    while (input != s_inputPageChanged && !g_bQuitting) {
        g_clickRegionCount = 0;
        bool bAny = false;
        for (int before = quest - 1; before >= 0; --before) {
            if (g_mapQuests[before].xPosLo != 0 && g_mapQuests[before].flags >= 0) {
                bAny = true;
            }
        }
        if (bAny != bPreviousEnabled) {
            bPreviousEnabled = bAny;
            if (bAny) {
                previous->m_animation->Play(FXB_Normal, 1.0f, 0, 0, 1.0f);
                previous->m_enabled = true;
            } else {
                previous->m_animation->Play(FXB_Disabled, 1.0f, 0, 0, 1.0f);
                previous->m_enabled = false;
                if (g_pPauseMenu->m_hoveredButton == s_buttonPrevious) {
                    g_pPauseMenu->m_hoveredButton = -1;
                }
            }
        }
        if (bAny) {
            int x = g_hudWidth / 15 - 11;
            int y = g_hudHeight / 2 - 9;
            AddClickRegion(s_regionPrevious, x, y, x + 20, y + 20);
        }
        bAny = false;
        for (int after = quest + 1; after < s_treasureMapQuestCount; ++after) {
            if (g_mapQuests[after].xPosLo != 0 && g_mapQuests[after].flags >= 0) {
                bAny = true;
            }
        }
        if (bAny != bNextEnabled) {
            bNextEnabled = bAny;
            if (bAny) {
                next->m_animation->Play(FXB_Normal, 1.0f, 0, 0, 1.0f);
                next->m_enabled = true;
            } else {
                next->m_animation->Play(FXB_Disabled, 1.0f, 0, 0, 1.0f);
                next->m_enabled = false;
                if (g_pPauseMenu->m_hoveredButton == s_buttonNext) {
                    g_pPauseMenu->m_hoveredButton = -1;
                }
            }
        }
        if (bAny) {
            int x = g_hudWidth - g_hudWidth / 15 - 9;
            int y = g_hudHeight / 2 - 9;
            AddClickRegion(s_regionNext, x, y, x + 20, y + 20);
        }
#ifdef PIRATES_MODERN
        legend.Set(bPreviousEnabled && bNextEnabled ? "<DPADLEFT> <DPADRIGHT> Maps   <B> Resume"
                   : bPreviousEnabled             ? "<DPADLEFT> Previous map   <B> Resume"
                   : bNextEnabled                 ? "<DPADRIGHT> Next map   <B> Resume"
                                                  : "<B> Resume");
#endif
        input = GiveMapPiece((eMapQuestType)quest, g_playerXPosLo, g_playerYPosLo, MAP_PIECE_SHOW,
                             false);
        if (input == INPUT_KEY_VIRTUAL + VK_LEFT) {
            if (bPreviousEnabled) {
                do {
                    quest = (quest + s_treasureMapQuestCount - 1) % s_treasureMapQuestCount;
                } while (g_mapQuests[quest].xPosLo == 0 || g_mapQuests[quest].flags < 0);
            }
        } else if (input == INPUT_KEY_VIRTUAL + VK_RIGHT) {
            if (bNextEnabled) {
                do {
                    quest = (quest + 1) % s_treasureMapQuestCount;
                } while (g_mapQuests[quest].xPosLo == 0 || g_mapQuests[quest].flags < 0);
            }
        } else if (input == VK_ESCAPE) {
            break;
        }
    }
    RemovePauseMenuButton(g_pPauseMenu, s_buttonPrevious);
    RemovePauseMenuButton(g_pPauseMenu, s_buttonNext);
    ReleaseTreasureMapArt();
}
#endif
