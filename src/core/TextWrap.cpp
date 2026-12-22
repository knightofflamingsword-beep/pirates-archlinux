#include "core/TextWrap.h"

#include <string.h>

#include "core/String.h"
#include "core/Utf8.h"
#include "game/GameGlobals.h"
#include "render/HudDraw.h"

static const char s_ellipsis[] = "\xE2\x80\xA6";

int WordWrap(int width, int indent) {
    String text;
    String tail;
    text = g_strBuffer;
    int tailStart = text.Find("\n ");
    if (tailStart >= 0) {
        tail = text.Mid(tailStart, text.Length() - tailStart);
        text = text.Left(tailStart);
    }
    text.WordWrap(width);
    if (indent > 0) {
        int newline = text.Find('\n');
        if (newline >= 0) {
            int restStart = newline + 1;
            String rest;
            rest = text.Mid(restStart, text.Length() - restStart);
            if (rest.Length() != 0) {
                for (char* p = rest.m_chars; p < rest.m_chars + rest.Length(); p++) {
                    if (*p == '\n') {
                        *p = ' ';
                    }
                }
                rest.WordWrap(width - indent);
                text = text.Left(restStart);
                text += rest;
                String margin(' ', indent);
                margin.Insert(0, '\n');
                text.Replace("\n", margin.m_chars);
                text.TrimEnd(' ');
            }
        }
    }
    text += tail;
    for (char* p = text.m_chars; p < text.m_chars + text.Length(); p++) {
        if (*p == '_') {
            *p = ' ';
        }
    }
    strcpy(g_strBuffer, text.m_chars);
    int lines;
    if (text.Length() == 0) {
        lines = 0;
    } else {
        lines = text.Count('\n', 0) + 1;
    }
    return lines;
}

bool TruncateTextToLine(int width) {
    bool truncated = false;
    if (WordWrap(width, 0) > 0) {
        String text(g_strBuffer);
        int newline = text.Find('\n');
        if (newline >= 0) {
            text = text.Left(newline);
            text += s_ellipsis;
            strcpy(g_strBuffer, text.m_chars);
            truncated = true;
        }
    }
    return truncated;
}

int WordWrapToThreeLines(int width) {
    char saved[sizeof(g_strBuffer)];
    memmove(saved, g_strBuffer, sizeof(saved));
    int lines = WordWrap(width, 0);
    if (lines > 3) {
        int maxWidth = g_hudWidth * 7 / 8;
        while ((int)MeasureTextScaled(NULL, g_strBuffer) < maxWidth && lines > 3) {
            memmove(g_strBuffer, saved, sizeof(saved));
            width += 2;
            lines = WordWrap(width, 0);
        }
    }
    return lines;
}

bool TruncateTextToWidth(int maxWidth, FFont* font) {
    bool truncated = TruncateTextToLine(maxWidth);
    if ((int)MeasureTextScaled(font, g_strBuffer) <= maxWidth) {
        return truncated;
    }
    String text(g_strBuffer);
    const int ellipsisLength = static_cast<int>(strlen(s_ellipsis));
    if (text.Length() >= ellipsisLength
        && memcmp(text.m_chars + text.Length() - ellipsisLength, s_ellipsis, ellipsisLength) == 0) {
        text.Delete(text.Length() - ellipsisLength, ellipsisLength);
    }
    const int ellipsisWidth = static_cast<int>(MeasureTextScaled(font, s_ellipsis));
    while (text.Length() != 0) {
        if (ellipsisWidth + static_cast<int>(MeasureTextScaled(font, text.m_chars)) <= maxWidth) {
            break;
        }
        int previous = text.Length() - 1;
        while (previous > 0
               && (static_cast<unsigned char>(text.m_chars[previous]) & 0xC0) == 0x80) {
            --previous;
        }
        text.Delete(previous, text.Length() - previous);
    }
    text += s_ellipsis;
    strcpy(g_strBuffer, text.m_chars);
    return true;
}
