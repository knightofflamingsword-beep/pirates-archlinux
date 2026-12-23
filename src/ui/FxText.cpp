#include "ui/FxText.h"
#ifdef PIRATES_MODERN
#include <string_view>
#include "core/Utf8.h"
#endif

#include <math.h>
#include <string.h>

#include <NiPoint3.h>

#include "game/GameGlobals.h"
#include "ui/FFont.h"
#include "ui/FxPane.h"

// The background pane's depth, behind the text.
static const float s_textBackgroundDepth = 0.1f;

FxText::FxText(const char* text, const char* name, const char* fontPath, int flags, float x, float y, float z,
               float scale, bool passThrough, FxWidget* parent)
    : FxWidget(name, NULL, x, y, z, 1.0f, parent) {
    m_flags = flags;
    m_text = text;
    NiColorA color = NiColorA::WHITE;
    m_pBackground = NULL;
    FFont* font;
    for (font = g_pFontList; font != NULL; font = font->m_pNext) {
        if (font->IsNamed(fontPath)) {
            break;
        }
    }
    m_pText = CreateFontText(font, NiPoint3::ZERO, text, flags, color);
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_spRoot == NULL) {
        m_passThrough = passThrough;
        return;
    }
#endif
    m_pText->m_spRoot->SetScale(fabsf(scale));
    AttachChild(m_pText->m_spRoot, true);
    UpdateProperties();
    Update(0.0f, true);
    m_passThrough = passThrough;
}

FxText::~FxText() {
    if (m_pText != NULL) {
        delete m_pText;
        m_pText = NULL;
    }
}

bool FxText::OnMouse(unsigned int x, unsigned int y, unsigned int flags) {
    FxWidget* parent = static_cast<FxWidget*>(GetParent());
    if (parent != NULL && parent->m_label == this) {
        return parent->OnMouse(x, y, flags);
    }
    return FxWidget::OnMouse(x, y, flags);
}

void FxText::SetMouseOver(bool over) {
    FxWidget* parent = static_cast<FxWidget*>(GetParent());
    if (parent != NULL && parent->m_label == this) {
        parent->SetMouseOver(over);
        return;
    }
    FxWidget::SetMouseOver(over);
}

void FxText::SetText(const char* text) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL || text == NULL) {
        return;
    }
#endif
    if (strcmp(m_text.m_chars, text) != 0) {
        m_pText->SetText(text);
        m_text = text;
    }
}

void FxText::AppendChar(char c, NiColorA color) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL) {
        return;
    }
#endif
    char text[2];
    text[0] = c;
    text[1] = '\0';
    m_pText->Append(text, color);
    m_text.AppendChar(c);
}

float FxText::GetTextWidth(int count) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_font == NULL) {
        return 0.0f;
    }
#endif
    if (strcmp(m_text.m_chars, "") == 0) {
        return 0.0f;
    }
    if (count == FXT_WHOLE_TEXT) {
        return MeasureText(m_pText->m_font, m_text.m_chars, false);
    }
    m_text.Unlock();
    String prefix;
#ifdef PIRATES_MODERN
    if (m_pText->m_font->IsUnicodeFont() && count >= 0) {
        const std::string_view text(m_text.m_chars != NULL ? m_text.m_chars : "");
        std::size_t byteOffset = 0;
        if (Utf8::ByteOffsetForCodePoint(text, static_cast<std::size_t>(count), byteOffset)) {
            prefix.Assign(text.data(), static_cast<int>(byteOffset));
        } else {
            prefix = m_text;
        }
    } else
#endif
    {
        prefix.Assign(m_text.m_chars, count);
    }
    return MeasureText(m_pText->m_font, prefix.m_chars, false);
}

void FxText::SetColor(NiColorA color) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_font == NULL) {
        return;
    }
#endif
    m_pText->SetColor(color);
    String visible = m_pText->m_font->VisibleCharacters(m_text.m_chars);
#ifdef PIRATES_MODERN
    if (m_pText->m_font->IsUnicodeFont()) {
        // VisibleCharacters is UTF-8 for Unicode fonts: advance the quad index by scalar, not by byte.
        const std::string_view bytes(visible.m_chars != NULL ? visible.m_chars : "");
        std::size_t offset = 0;
        unsigned int quad = 0;
        const NiColorA white(1.0f, 1.0f, 1.0f, 1.0f);
        while (offset < bytes.size()) {
            char32_t codePoint = 0;
            std::size_t nextOffset = offset;
            if (Utf8::DecodeNext(bytes, offset, codePoint, nextOffset) != Utf8::DecodeStatus::Success) {
                codePoint = '?';
                nextOffset = offset + 1;
            }
            if (codePoint < 0x20 || codePoint == 0x7f) {
                m_pText->SetQuadColor(quad, white);
            }
            ++quad;
            offset = nextOffset;
        }
        return;
    }
#endif
    for (int i = 0; i < visible.Length(); i++) {
        if (!IsPrintChar(visible.m_chars[i])) {
            m_pText->SetQuadColor(i, NiColorA(1.0f, 1.0f, 1.0f, 1.0f));
        }
    }
}

void FxText::SetBackground(NiColorA color) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_font == NULL) {
        return;
    }
#endif
    bool created = false;
    if (m_pBackground == NULL) {
        m_pBackground = new FxPane(NULL, NULL, 0.0f, 0.0f, 0.0f, 1.0f, NULL);
        created = true;
    }
    // Around the text as its alignment places it, one line high above the position (above and below it when the
    // text is centred vertically).
    NiRect<float> rect;
    if (m_flags & FTF_LEFT) {
        rect.m_left = 0.0f;
        rect.m_right = GetTextWidth(FXT_WHOLE_TEXT);
    } else if (m_flags & FTF_CENTRED) {
        rect.m_left = -(GetTextWidth(FXT_WHOLE_TEXT) * 0.5f);
        rect.m_right = GetTextWidth(FXT_WHOLE_TEXT) * 0.5f;
    } else {
        rect.m_left = -GetTextWidth(FXT_WHOLE_TEXT);
        rect.m_right = 0.0f;
    }
    float lineHeight = m_pText->m_font->m_lineHeight;
    if (m_flags & FTF_MIDDLE) {
        rect.m_bottom = -lineHeight;
        rect.m_top = lineHeight;
    } else {
        rect.m_bottom = 0.0f;
        rect.m_top = lineHeight;
    }
    if (created) {
        m_pBackground->SetImage(NULL, rect, NULL, color);
        AttachWidget(m_pBackground);
    } else {
        m_pBackground->SetRect(rect, true);
        m_pBackground->SetColor(color);
    }
    NiPoint3 position = m_pBackground->GetPosition();
    position.z = s_textBackgroundDepth;
    m_pBackground->SetPosition(position);
}

void FxText::SetTextScale(float scale) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_spRoot == NULL) {
        return;
    }
#endif
    m_pText->m_spRoot->SetScale(fabsf(scale));
}

void FxText::LoadBinary(NiStream& stream) {
    int fontPathLength = 0;
    FxWidget::LoadBinary(stream);
    float version;
    stream.Istr().Read(&version, sizeof(version));
    stream.Istr().Read(&fontPathLength, sizeof(fontPathLength));
    char fontPath[512];
    stream.Istr().Read(fontPath, fontPathLength);
    fontPath[fontPathLength] = '\0';
    int textLength;
    stream.Istr().Read(&textLength, sizeof(textLength));
    stream.Istr().Read(m_text.GetBuffer(textLength), textLength);
    m_text.ReleaseBuffer(textLength);
    stream.Istr().Read(&m_flags, sizeof(m_flags));
    FFont* font;
    for (font = g_pFontList; font != NULL; font = font->m_pNext) {
        if (font->IsNamed(fontPath)) {
            break;
        }
    }
    m_pText = CreateFontText(font, NiPoint3::ZERO, m_text.m_chars, m_flags, NiColorA::WHITE);
}

void FxText::SaveBinary(NiStream& stream) {
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_font == NULL || m_pText->m_spRoot == NULL) {
        return;
    }
#endif
    DetachChild(m_pText->m_spRoot);
    FxWidget::SaveBinary(stream);
    float version = 1.0f;
    stream.Ostr().Write(&version, sizeof(version));
    int fontPathLength = strlen(m_pText->m_font->m_path);
    stream.Ostr().Write(&fontPathLength, sizeof(fontPathLength));
    stream.Ostr().Write(m_pText->m_font->m_path, strlen(m_pText->m_font->m_path));
    int textLength = m_text.Length();
    stream.Ostr().Write(&textLength, sizeof(textLength));
    stream.Ostr().Write(m_text.m_chars, m_text.Length());
    stream.Ostr().Write(&m_flags, sizeof(m_flags));
    AttachChild(m_pText->m_spRoot, true);
}

void FxText::PostLinkObject(NiStream& stream) {
    FxWidget::PostLinkObject(stream);
#ifdef PIRATES_MODERN
    if (m_pText == NULL || m_pText->m_spRoot == NULL) {
        return;
    }
#endif
    AttachChild(m_pText->m_spRoot, true);
    UpdateProperties();
    Update(0.0f, true);
}
