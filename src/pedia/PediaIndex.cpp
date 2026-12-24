#include "pedia/Pedia.h"

#include <string.h>
#include <string>
#include <string_view>
#include <utility>

#include "core/AssetIndex.h"
#include "pedia/PediaUtf8.h"

#include "core/TextFormat.h"
#include "game/GameGlobals.h"
#include "input/Input.h"
#include "menu/PauseMenu.h"
#include "pedia/PediaNavigation.h"
#include "pedia/PediaScreen.h"
#include "ui/FxWidgets.h"

Pedia g_pedia;

Pedia::Pedia() {
    m_topics = NULL;
    m_sortedTopics = NULL;
    m_pageTopics = NULL;
    m_bOpen = false;
    m_bOwnsWidgetLibrary = false;
}

Pedia::~Pedia() {
    m_spCamera = NULL;
    m_lineCount = 0;
    m_spPictureModel = NULL;
    m_pictureKind = PEDIA_PICTURE_OTHER;
    m_picture.Reset();
    m_bOpen = false;
    m_bArticleShown = false;
    m_linkCount = 0;
    m_selectedLink.text.Clear();
    m_selectedLink.value = -1;
    m_letters.Clear();
    m_spacedLetters.Clear();
    if (m_topics != NULL) {
        delete m_topics;
        m_topics = NULL;
    }
}

void Pedia::Init() {
    m_spCamera = NULL;
    m_lineCount = 0;
    m_lines.SetSize(PEDIA_LINES_INITIAL_SIZE);
    m_pictureKind = PEDIA_PICTURE_OTHER;
    m_spPictureModel = NULL;
    m_picture.Reset();
    m_bOpen = false;
    m_bArticleShown = false;
    m_linkCount = 0;
    m_selectedLink.text.Clear();
    m_selectedLink.value = -1;
    m_lastCursorX = -1;
    m_lastCursorY = -1;
    LoadTitles();
    g_textFormatter.SetText("ABCDEFGHIJKLMNOPQRSTUVWXYZ");
    m_letters = PediaUtf8::DecodeCp1251(std::string_view(g_strBuffer.m_chars, g_strBuffer.Length())).c_str();
    m_currentTopic = PediaUtf8::At(m_letters.m_chars, 0).c_str();
    m_letterCount = static_cast<int>(PediaUtf8::CodePointCount(m_letters.m_chars));
    m_spacedLetters.Clear();
    for (int i = 0; i < m_letterCount; ++i) {
        if (i != 0) m_spacedLetters += " ";
        m_spacedLetters += PediaUtf8::At(m_letters.m_chars, static_cast<std::size_t>(i)).c_str();
    }
}

void Pedia::Open() {
    if (!m_document.Empty()) {
        if (g_pInterface == NULL) {
            m_bOwnsWidgetLibrary = true;
            g_pInterface = new FInterface;
            g_pInterface->m_widgets = g_pPauseMenu->m_widgets;
        } else {
            m_bOwnsWidgetLibrary = false;
        }
        ClearHistory();
        m_currentTopic = PediaUtf8::At(m_letters.m_chars, 0).c_str();
        m_bOpen = true;
        m_nextPage = PEDIA_PAGE_INDEX;
        SortTopics();
    }
}
void Pedia::Close() {
    if (m_bOwnsWidgetLibrary && g_pPauseMenu != NULL && g_pInterface != NULL) {
        delete g_pInterface;
        g_pInterface = NULL;
    }
    m_bOpen = false;
    ClearHistory();
    FlushInput();
    if (m_sortedTopics != NULL) {
        delete m_sortedTopics;
        m_sortedTopics = NULL;
    }
}

void GetPediaFileName(String* path) {
    *path = "opedia" + g_textFormatter.GetLanguageCode() + ".txt";
}

bool Pedia::HasCursorMoved() {
    if (m_lastCursorX == g_cursorX && m_lastCursorY == g_cursorY) {
        return false;
    }
    return true;
}

void Pedia::LoadTitles() {
    String path;
    GetPediaFileName(&path);
    AssetStream file;
    if (file.Open(path.m_chars, FM_Read, FF_None, 0) != FR_Ok) {
        m_document = Utf8Text();
        return;
    }
    const DWORD byteCount = file.GetLength();
    std::string raw(static_cast<std::size_t>(byteCount), '\0');
    DWORD offset = 0;
    while (offset < byteCount) {
        const DWORD remaining = byteCount - offset;
        const DWORD bytesRead = file.Read(raw.data() + offset, remaining);
        if (bytesRead == 0 || bytesRead > remaining) {
            file.Close();
            m_document = Utf8Text();
            return;
        }
        offset += bytesRead;
    }
    file.Close();
    Utf8Text document;
    if (!PediaUtf8::TryCreateDocument(raw, document)) {
        m_document = Utf8Text();
        return;
    }
    m_document = std::move(document);
    m_titles.RemoveAll();
    m_titlePositions.RemoveAll();
    if (m_topics != NULL) { delete m_topics; m_topics = NULL; }
    m_topics = new PediaTopic;
    PediaTopic* last = m_topics;
    const std::string_view bytes = m_document.Bytes();
    std::size_t position = 0;
    std::string_view sourceLine;
    while (PediaUtf8::ReadLine(bytes, position, sourceLine)) {
        if (!sourceLine.empty() && sourceLine.front() == PEDIA_TITLE_MARK) {
            const std::string titleBytes(sourceLine.substr(1));
            String originalTitle = titleBytes.c_str();
            m_titles.Add(originalTitle);
            const std::string foldedBytes = PediaUtf8::CaseFold(titleBytes);
            String key = foldedBytes.c_str();
            m_titlePositions.SetAt(&key, static_cast<int>(position));
            last->m_next = new PediaTopic;
            last->m_next->m_prev = last;
            last = last->m_next;
            last->m_title = originalTitle;
        }
    }
}
// The text of an article, its lines each ending in a newline and the comment lines left out; the hidden article of
// that title when there is one.
String Pedia::ReadArticle(String title) {
    String text;
    const std::string foldedBytes = PediaUtf8::CaseFold(title.m_chars);
    String key = foldedBytes.c_str();
    String hiddenKey = key + PEDIA_TITLE_MARK;
    int position = -1;
    if (!m_titlePositions.GetAt(&hiddenKey, position)) {
#ifdef PIRATES_BUGFIX
        if (!m_titlePositions.GetAt(&key, position)) return text;
#else
        m_titlePositions.GetAt(&key, position);
#endif
    }
    const std::string_view bytes = m_document.Bytes();
    if (position < 0 || static_cast<std::size_t>(position) > bytes.size()) return text;
    std::size_t cursor = static_cast<std::size_t>(position);
    std::string_view sourceLine;
    while (PediaUtf8::ReadLine(bytes, cursor, sourceLine)) {
        if (!sourceLine.empty() && sourceLine.front() == PEDIA_TITLE_MARK) break;
        if (sourceLine.empty()) {
            text.Append("\n", 1);
        } else if (sourceLine.front() != PEDIA_COMMENT_MARK) {
            text.Append(sourceLine.data(), static_cast<int>(sourceLine.size()));
            text.Append("\n", 1);
        }
    }
    if (text.Length() != 0) {
        text.TrimEnd("\n");
        text += "\n";
    }
    return text;
}
// The title as the pedia writes it, found ignoring case; the hidden article's title when there is one, else "".
String Pedia::FindArticleTitle(String title) {
    String found;
    found.Clear();
    for (unsigned int i = 0; i < m_titles.GetSize(); i++) {
        if (PediaUtf8::CaseEqual(title.m_chars, m_titles.GetAt(i).m_chars)) {
            found = m_titles.GetAt(i);
            break;
        }
    }
    title = title + PEDIA_TITLE_MARK;
    for (unsigned int i = 0; i < m_titles.GetSize(); i++) {
        if (PediaUtf8::CaseEqual(title.m_chars, m_titles.GetAt(i).m_chars)) {
            found = m_titles.GetAt(i);
            break;
        }
    }
    return found;
}

// The title as the pedia writes it, found ignoring case, or "".
String Pedia::FindTitle(String title) {
    int count = m_titles.GetSize();
    for (int i = 0; i < count; i++) {
        if (PediaUtf8::CaseEqual(m_titles.GetAt(i).m_chars, title.m_chars)) {
            return m_titles.GetAt(i);
        }
    }
    return "";
}
