#include "ui/FxText.h"

#include "core/Utf8.h"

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
    if (strcmp(m_text.m_chars, text) != 0) {
        m_pText->SetText(text);
        m_text = text;
    }
}

void FxText::AppendChar(char c, NiColorA color) {
    char text[2];
    text[0] = c;
    text[1] = '\0';
    m_pText->Append(text, color);
    m_text.AppendChar(c);
}

float FxText::GetTextWidth(int count) {
    if (strcmp(m_text.m_chars, "") == 0) {
        return 0.0f;
    }
    if (count == FXT_WHOLE_TEXT) {
        return MeasureText(m_pText->m_font, m_text.m_chars, false);
    }
    m_text.Unlock();
    int byteLength = 0;
    int codePoints = 0;
    const int textLength = m_text.Length();
    while (byteLength < textLength && codePoints < count) {
        size_t offset = static_cast<size_t>(byteLength);
        uint32_t codePoint = 0;
        if (!Utf8::DecodeNext(m_text.m_chars, static_cast<size_t>(textLength), &offset, &codePoint)) {
            offset = static_cast<size_t>(byteLength + 1);
        }
        byteLength = static_cast<int>(offset);
        ++codePoints;
    }
    String prefix;
    prefix.Assign(m_text.m_chars, byteLength);
    return MeasureText(m_pText->m_font, prefix.m_chars, false);
}

void FxText::SetColor(NiColorA color) {
    m_pText->SetColor(color);
    String visible = m_pText->m_font->VisibleCharacters(m_text.m_chars);
    int quad = 0;
    for (size_t byte = 0; byte < static_cast<size_t>(visible.Length());) {
        size_t offset = byte;
        uint32_t codePoint = 0;
        if (!Utf8::DecodeNext(visible.m_chars, static_cast<size_t>(visible.Length()), &offset, &codePoint)) {
            codePoint = '?';
            offset = byte + 1;
        }
        if (codePoint < 0x20 || (codePoint >= 0x7F && codePoint <= 0x9F)) {
            m_pText->SetQuadColor(quad, NiColorA(1.0f, 1.0f, 1.0f, 1.0f));
        }
        byte = offset;
        ++quad;
    }
}

void FxText::SetBackground(NiColorA color) {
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
    AttachChild(m_pText->m_spRoot, true);
    UpdateProperties();
    Update(0.0f, true);
}
