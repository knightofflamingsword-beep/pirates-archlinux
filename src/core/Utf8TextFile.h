#pragma once

#include "core/Utf8Text.h"

// Reads an asset through AssetStream, preserving the normal loose-file/archive lookup order.
// Accepts an optional leading UTF-8 BOM, then validates the complete file with Utf8Text's
// strict user-text rules. On failure, output is left unchanged. If supplied, failureStage
// identifies whether opening, reading, or UTF-8 validation failed.
bool ReadUtf8TextAsset(
    const char* path,
    Utf8Text& output,
    const char** failureStage = nullptr);
