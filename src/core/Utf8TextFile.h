#pragma once

#include "core/Utf8Text.h"

// Reads an asset through AssetStream, preserving the normal loose-file/archive lookup order.
// Accepts an optional leading UTF-8 BOM, then validates the complete file with Utf8Text's
// strict user-text rules. On failure, output is left unchanged.
bool ReadUtf8TextAsset(const char* path, Utf8Text& output);

// Diagnostic variant for callers that need to report the failure stage without changing
// the original two-argument function type used by existing reader callbacks.
bool ReadUtf8TextAssetWithDiagnostics(
    const char* path,
    Utf8Text& output,
    const char** failureStage);
