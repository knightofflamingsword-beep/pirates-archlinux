#include "core/TextWrap.h"

#include <string.h>

#include "core/String.h"
#include "game/GameGlobals.h"
#include "render/HudDraw.h"

static const char s_ellipsis = '\x85';

static void CopyToGameTextBuffer(const char* text) {
    if (text == NULL) text = "";
    size_t length = strlen(text);
    if (length >= sizeof(g_strBuffer)) length = sizeof(g_strBuffer) - 1;
    memmove(g_strBuffer, text, length);
    g_strBuffer[length] = '\0';
}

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
    CopyToGameTextBuffer(text.m_chars);
    int lines = 0;
    if (g_strBuffer[0] != '\0') {
        lines = 1;
        for (const char* p = g_strBuffer; *p != '\0'; ++p) {
            if (*p == '\n') ++lines;
        }
    }
    return lines;
}

bool TruncateTextToLine(int width) {
    bool truncated = false;
    if (WordWrap(width, 0) > 0) {
        String text(g_strBuffer);
        int newline = text.Find('\n');
        if (newline >= 0 && newline <= width) {
            text = text.Left(newline);
            text.AppendChar(s_ellipsis);
            CopyToGameTextBuffer(text.m_chars);
            truncated = true;
        } else if (text.Length() > width) {
            text = text.Left(width - 1);
            text.AppendChar(s_ellipsis);
            CopyToGameTextBuffer(text.m_chars);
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
    text.TrimEnd(s_ellipsis);
    int ellipsisWidth = (int)MeasureTextScaled(font, "\x85");
    while (text.Length() != 0) {
        if (ellipsisWidth + (int)MeasureTextScaled(font, text.m_chars) <= maxWidth) {
            break;
        }
        text.Delete(text.Length() - 1, 1);
    }
    text.AppendChar(s_ellipsis);
    CopyToGameTextBuffer(text.m_chars);
    return true;
}
