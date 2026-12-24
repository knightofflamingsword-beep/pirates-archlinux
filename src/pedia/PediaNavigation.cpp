#ifdef PIRATES_MODERN
#include "pedia/PediaNavigation.h"

#include <string.h>

#include "core/TextFormat.h"
#include "game/GameGlobals.h"
#include "input/Input.h"
#include "menu/PauseMenu.h"
#include "pedia/PediaScreen.h"
#include "pedia/PediaUtf8.h"
#include "render/FAnimation.h"
#include "render/HudDraw.h"

// The label's text size (percent); it is kept between PEDIA_PAGE_LEFT and PEDIA_PAGE_RIGHT.
const int PEDIA_LABEL_SIZE = 55;

// The name of the navigation button under the mouse (or the one the menu keys are on), below the buttons.
void Pedia::DrawNavigationLabel() {
    String label;
    PauseMenu* menu = g_pPauseMenu;
    int x;
    const char* name;
    if (menu->m_buttons[PEDIA_BUTTON_INDEX]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
        menu->m_hoveredButton == PEDIA_BUTTON_INDEX) {
        x = 320;
        name = "Home";
    } else if (menu->m_buttons[PEDIA_BUTTON_BACK]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_BACK) {
        x = 270;
        name = "Back";
    } else if (menu->m_buttons[PEDIA_BUTTON_FORWARD]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_FORWARD) {
        x = 370;
        name = "Forward";
    } else if (menu->m_buttons[PEDIA_BUTTON_LEFT]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_LEFT) {
        x = 70;
        name = "Previous";
    } else if (menu->m_buttons[PEDIA_BUTTON_RIGHT]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_RIGHT) {
        x = 570;
        name = "Next";
    } else {
        return;
    }
    int y = GetLinesPerPage() * (int)m_lineHeight + 108;
    g_textFormatter.SetText(name);
    label = g_strBuffer;
    g_hudTextSize = PEDIA_LABEL_SIZE;
    int width = (int)MeasureTextScaled(NULL, label.m_chars);
    int halfWidth = (int)(width * 0.5f + 0.5f);
    if (x - halfWidth < PEDIA_PAGE_LEFT) {
        x = halfWidth + PEDIA_PAGE_LEFT;
    } else if (halfWidth + x > PEDIA_PAGE_RIGHT) {
        x = PEDIA_PAGE_RIGHT - halfWidth;
    }
    g_hudTextSize = PEDIA_LABEL_SIZE;
    DrawHudText(NULL, g_strBuffer, x, y, PEDIA_LABEL_SIZE, 0xffffffff, HUD_ALIGN_CENTRED, -1, 0);
}

// The next listed article after the one shown, or the index page after this one; nothing for an article the index
// does not list.
void Pedia::ShowNext(int page) {
    String topic;
    if (page == PEDIA_PAGE_ARTICLE) {
        if (!IsListedTitle(m_articleTitle)) {
            return;
        }
        topic = GetNextTopic(PEDIA_PAGE_ARTICLE);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bArticleShown = false;
            m_nextPage = PEDIA_PAGE_ARTICLE;
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        topic = GetNextTopic(PEDIA_PAGE_INDEX);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bIndexShown = false;
            m_nextPage = PEDIA_PAGE_INDEX;
        }
    }
    PlayMenuSound(MNS_Select);
}

void Pedia::ShowPrevious(int page) {
    String topic;
    if (page == PEDIA_PAGE_ARTICLE) {
        if (!IsListedTitle(m_articleTitle)) {
            return;
        }
        topic = GetPreviousTopic(PEDIA_PAGE_ARTICLE);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bArticleShown = false;
            m_nextPage = PEDIA_PAGE_ARTICLE;
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        topic = GetPreviousTopic(PEDIA_PAGE_INDEX);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bIndexShown = false;
            m_nextPage = PEDIA_PAGE_INDEX;
        }
    }
    PlayMenuSound(MNS_Select);
}

// The article after m_currentTopic in alphabetical order (the first after the last), or where the next index page
// starts: a letter, or a title whose following titles start it.
String Pedia::GetNextTopic(int page) {
    String result;
    result.Clear();
    if (page == PEDIA_PAGE_ARTICLE) {
        String title;
        for (PediaTopic* topic = m_sortedTopics->m_next; topic != NULL; topic = topic->m_next) {
            title = topic->m_title;
            if (PediaUtf8::CaseCompare(title.m_chars, m_currentTopic.m_chars) == 0) {
                PediaTopic* next = topic->m_next;
                if (next == NULL) {
                    next = m_sortedTopics->m_next;
                    if (next == NULL) {
                        break;
                    }
                }
                // Skip anything shorter than a title (an index letter), at most a thousand times.
                int tries = 0;
                while (PediaUtf8::CodePointCount(next->m_title.m_chars) < 2 && ++tries <= 1000) {
                    next = next->m_next;
                    if (next == NULL) {
                        next = m_sortedTopics->m_next;
                        if (next == NULL) {
                            return result;
                        }
                    }
                }
                if (PediaUtf8::CodePointCount(next->m_title.m_chars) > 1) {
                    result = next->m_title;
                }
                break;
            }
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        String letter;
        String start;
        String topicLetter;
        int capacity = GetTopicsPerColumn();
        PediaTopic* topic = m_sortedTopics->m_next;
        int count = 0;
        bool atLetter;
        start = m_currentTopic;
        letter = PediaUtf8::First(m_currentTopic.m_chars).c_str();
        if (PediaUtf8::CodePointCount(m_currentTopic.m_chars) == 1) {
            atLetter = true;
            count = PediaUtf8::IndexOf(m_letters.m_chars, letter.m_chars);
            while (PediaUtf8::CaseCompare(PediaUtf8::First(letter.m_chars), PediaUtf8::First(topic->m_title.m_chars)) > 0) {
                topic = topic->m_next;
                if (topic == NULL) {
                    letter = PediaUtf8::At(m_letters.m_chars, 0).c_str();
                    topic = m_sortedTopics;
                }
            }
            int skipped = PediaUtf8::IndexOf(m_letters.m_chars, letter.m_chars) - count;
            if (skipped < 0) {
                skipped += m_letterCount;
            }
            count = skipped + 1;
            start = topic->m_title;
        } else {
            atLetter = false;
            while (PediaUtf8::CaseCompare(start.m_chars, topic->m_title.m_chars) != 0) {
                topic = topic->m_next;
            }
        }
        // Count the rows of the page from the start on: each title, and each letter heading passed.
        while (count != capacity) {
            topic = topic->m_next;
            if (topic == NULL) {
                topic = m_sortedTopics->m_next;
            }
            topicLetter = PediaUtf8::First(topic->m_title.m_chars).c_str();
            if (PediaUtf8::CaseCompare(PediaUtf8::First(letter.m_chars), PediaUtf8::First(topicLetter.m_chars)) != 0) {
                atLetter = true;
                int from = PediaUtf8::IndexOf(m_letters.m_chars, letter.m_chars);
                
                int to = PediaUtf8::IndexOf(m_letters.m_chars, topicLetter.m_chars);
                int letters = to - from;
                if (letters < 0) {
                    letters += m_letterCount;
                }
                count += letters;
                letter = topicLetter;
                if (count > capacity) {
                    letter = PediaUtf8::At(m_letters.m_chars, static_cast<std::size_t>((m_letterCount - count + to + capacity) % m_letterCount)).c_str();
                    count = capacity;
                } else if (count < capacity) {
                    count++;
                    start = topic->m_title;
                    atLetter = false;
                }
                continue;
            }
            atLetter = false;
            start = topic->m_title;
            count++;
        }
        if (atLetter) {
            result = letter;
        } else {
            result = FindTitle(start);
        }
    }
    return result;
}

// The article before m_currentTopic in alphabetical order (the last before the first), or where the index page
// before this one starts.
String Pedia::GetPreviousTopic(int page) {
    String result;
    result.Clear();
    if (page == PEDIA_PAGE_ARTICLE) {
        String title;
        String previous;
        previous.Clear();
        PediaTopic* topic = m_sortedTopics->m_next;
        while (topic != NULL) {
            title = topic->m_title;
            if (previous.Length() != 0 && PediaUtf8::CaseCompare(title.m_chars, m_currentTopic.m_chars) == 0) {
                result = previous;
                break;
            }
            previous = topic->m_title;
            topic = topic->m_next;
            if (topic == NULL) {
                topic = m_sortedTopics->m_next;
            }
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        String letter;
        String start;
        String pageLetter;
        int capacity = GetTopicsPerColumn();
        PediaTopic* first = m_sortedTopics->m_next;
        PediaTopic* last = first;
        while (last->m_next != NULL) {
            last = last->m_next;
        }
        PediaTopic* topic;
        bool atLetter;
        start = m_currentTopic;
        letter = PediaUtf8::First(m_currentTopic.m_chars).c_str();
        pageLetter = letter;
        if (PediaUtf8::CodePointCount(m_currentTopic.m_chars) == 1) {
            atLetter = true;
            topic = first;
            while (PediaUtf8::CaseCompare(PediaUtf8::First(letter.m_chars), PediaUtf8::First(topic->m_title.m_chars)) > 0) {
                topic = topic->m_next;
                if (topic == NULL) {
                    letter = PediaUtf8::At(m_letters.m_chars, 0).c_str();
                    topic = m_sortedTopics;
                }
            }
            if (topic->m_prev != m_sortedTopics) {
                topic = topic->m_prev;
            } else {
                topic = last;
            }
            letter = PediaUtf8::First(topic->m_title.m_chars).c_str();
            
            start = topic->m_title;
        } else {
            atLetter = false;
            topic = last;
            while (PediaUtf8::CaseCompare(start.m_chars, topic->m_title.m_chars) != 0) {
                topic = topic->m_prev;
            }
        }
        // Walk back a page's rows: each title, and each letter heading passed.
        int remaining = capacity;
        if (remaining <= 0) {
            if (!atLetter) {
                goto atTitle;
            }
            goto atPageLetter;
        }
        do {
            topic = topic->m_prev;
            if (topic == m_sortedTopics) {
                topic = last;
            }
            if (PediaUtf8::CaseCompare(PediaUtf8::First(topic->m_title.m_chars), PediaUtf8::First(pageLetter.m_chars)) == 0) {
                if (--remaining == 0) {
                    goto atTitle;
                }
            } else {
                String fromLetter = pageLetter;
                
                int from = PediaUtf8::IndexOf(m_letters.m_chars, fromLetter.m_chars);
                String toLetter;
                toLetter = PediaUtf8::First(topic->m_title.m_chars).c_str();
                
                int letters = from - PediaUtf8::IndexOf(m_letters.m_chars, toLetter.m_chars);
                if (letters < 0) {
                    letters += m_letterCount;
                }
                while (remaining > 0 && letters > 0) {
                    remaining--;
                    from = (m_letterCount + from - 1) % m_letterCount;
                    letters--;
                    pageLetter = PediaUtf8::At(m_letters.m_chars, static_cast<std::size_t>(from)).c_str();
                }
                if (remaining == 0) {
                    goto atPageLetter;
                }
                if (--remaining == 0) {
                    goto atTitle;
                }
            }
        } while (remaining > 0);
    atTitle:
        result = FindTitle(topic->m_title);
        return result;
    atPageLetter:
        
        pageLetter = PediaUtf8::At(m_letters.m_chars, static_cast<std::size_t>((PediaUtf8::IndexOf(m_letters.m_chars, pageLetter.m_chars) + 1) % m_letterCount)).c_str();
        result = pageLetter;
    }
    return result;
}

void Pedia::ClearHistory() {
    for (int i = 0; i < PEDIA_HISTORY_SIZE; i++) {
        m_history[i].text.Clear();
        m_history[i].value = -1;
    }
    m_historyMove = -1;
    m_historyLast = -1;
    m_historyPos = -1;
    m_historyFirst = 0;
    m_bRecordHistory = true;
}

// Records the page opened after the current one in the history (dropping what was forward of it), unless a history
// move opened it. The ring's oldest entry goes when it is full.
void Pedia::PushHistory(String topic, int kind) {
    if (!m_bRecordHistory) {
        m_bRecordHistory = true;
    } else if (topic.Length() != 0 && kind != -1) {
        if ((m_historyLast != -1 && m_historyLast + 1 == m_historyFirst) ||
            (m_historyLast == PEDIA_HISTORY_SIZE - 1 && m_historyFirst == 0)) {
            m_historyFirst = (m_historyFirst + 1) % PEDIA_HISTORY_SIZE;
        }
        m_historyPos = (m_historyPos + 1) % PEDIA_HISTORY_SIZE;
        m_history[m_historyPos].Set(topic, kind);
        m_historyLast = m_historyPos;
    }
}

// After a history move: opens the entry it moved to and closes the page shown (an ePediaPage).
void Pedia::ApplyHistoryMove(int page) {
    if (m_historyMove != -1) {
        int kind = m_history[m_historyPos].value;
        m_currentTopic = m_history[m_historyPos].text;
        if (kind == PEDIA_HISTORY_ARTICLE) {
            m_nextPage = PEDIA_PAGE_ARTICLE;
        } else if (kind == PEDIA_HISTORY_LETTER || kind == PEDIA_HISTORY_INDEX_TITLE) {
            m_nextPage = PEDIA_PAGE_INDEX;
        }
        if (page == PEDIA_PAGE_ARTICLE) {
            m_bArticleShown = false;
            m_historyMove = -1;
            return;
        }
        if (page == PEDIA_PAGE_INDEX) {
            m_bIndexShown = false;
        }
        m_historyMove = -1;
    }
}

// Called, not inlined, by the navigation; only SortTopics has it inlined.
__declspec(noinline) bool IsListedTitle(String title) {
    if (title.Length() >= 1 && title.m_chars[title.Length() - 1] != PEDIA_TITLE_MARK) {
        return true;
    }
    return false;
}

void Pedia::HistoryForward() {
    if (m_historyPos != m_historyLast) {
        m_historyMove = 1;
        m_bRecordHistory = false;
        m_historyPos = (m_historyPos + 1) % PEDIA_HISTORY_SIZE;
        PlayMenuSound(MNS_Select);
    }
}

void Pedia::HistoryBack() {
    if (m_historyPos != m_historyFirst) {
        m_historyMove = 0;
        m_bRecordHistory = false;
        m_historyPos = (m_historyPos + PEDIA_HISTORY_SIZE - 1) % PEDIA_HISTORY_SIZE;
        PlayMenuSound(MNS_Select);
    }
}

// The mouse wheel: the article's scrollbar steps down (or up) steps times.
void Pedia::ScrollDown(int steps) {
    if (steps >= 1 && m_spScrollbar != NULL) {
        int step = m_spScrollbar->GetStep();
        for (; steps > 0; steps--) {
            m_spScrollbar->StepForward();
        }
        if (step != m_spScrollbar->GetStep()) {
            PlayMenuSound(MNS_MouseOver);
        }
    }
}

void Pedia::ScrollUp(int steps) {
    if (steps >= 1 && m_spScrollbar != NULL) {
        int step = m_spScrollbar->GetStep();
        for (; steps > 0; steps--) {
            m_spScrollbar->StepBack();
        }
        if (step != m_spScrollbar->GetStep()) {
            PlayMenuSound(MNS_MouseOver);
        }
    }
}

#else
#include "pedia/PediaNavigation.h"

#include <string.h>

#include "core/TextFormat.h"
#include "game/GameGlobals.h"
#include "input/Input.h"
#include "menu/PauseMenu.h"
#include "pedia/PediaScreen.h"
#include "render/FAnimation.h"
#include "render/HudDraw.h"

// The label's text size (percent); it is kept between PEDIA_PAGE_LEFT and PEDIA_PAGE_RIGHT.
const int PEDIA_LABEL_SIZE = 55;

// The name of the navigation button under the mouse (or the one the menu keys are on), below the buttons.
void Pedia::DrawNavigationLabel() {
    String label;
    PauseMenu* menu = g_pPauseMenu;
    int x;
    const char* name;
    if (menu->m_buttons[PEDIA_BUTTON_INDEX]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
        menu->m_hoveredButton == PEDIA_BUTTON_INDEX) {
        x = 320;
        name = "Home";
    } else if (menu->m_buttons[PEDIA_BUTTON_BACK]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_BACK) {
        x = 270;
        name = "Back";
    } else if (menu->m_buttons[PEDIA_BUTTON_FORWARD]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_FORWARD) {
        x = 370;
        name = "Forward";
    } else if (menu->m_buttons[PEDIA_BUTTON_LEFT]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_LEFT) {
        x = 70;
        name = "Previous";
    } else if (menu->m_buttons[PEDIA_BUTTON_RIGHT]->m_animation->GetActiveSequence(0) == FXB_Highlight ||
               menu->m_hoveredButton == PEDIA_BUTTON_RIGHT) {
        x = 570;
        name = "Next";
    } else {
        return;
    }
    int y = GetLinesPerPage() * (int)m_lineHeight + 108;
    g_textFormatter.SetText(name);
    label = g_strBuffer;
    g_hudTextSize = PEDIA_LABEL_SIZE;
    int width = (int)MeasureTextScaled(NULL, label.m_chars);
    int halfWidth = (int)(width * 0.5f + 0.5f);
    if (x - halfWidth < PEDIA_PAGE_LEFT) {
        x = halfWidth + PEDIA_PAGE_LEFT;
    } else if (halfWidth + x > PEDIA_PAGE_RIGHT) {
        x = PEDIA_PAGE_RIGHT - halfWidth;
    }
    g_hudTextSize = PEDIA_LABEL_SIZE;
    DrawHudText(NULL, g_strBuffer, x, y, PEDIA_LABEL_SIZE, 0xffffffff, HUD_ALIGN_CENTRED, -1, 0);
}

// The next listed article after the one shown, or the index page after this one; nothing for an article the index
// does not list.
void Pedia::ShowNext(int page) {
    String topic;
    if (page == PEDIA_PAGE_ARTICLE) {
        if (!IsListedTitle(m_articleTitle)) {
            return;
        }
        topic = GetNextTopic(PEDIA_PAGE_ARTICLE);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bArticleShown = false;
            m_nextPage = PEDIA_PAGE_ARTICLE;
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        topic = GetNextTopic(PEDIA_PAGE_INDEX);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bIndexShown = false;
            m_nextPage = PEDIA_PAGE_INDEX;
        }
    }
    PlayMenuSound(MNS_Select);
}

void Pedia::ShowPrevious(int page) {
    String topic;
    if (page == PEDIA_PAGE_ARTICLE) {
        if (!IsListedTitle(m_articleTitle)) {
            return;
        }
        topic = GetPreviousTopic(PEDIA_PAGE_ARTICLE);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bArticleShown = false;
            m_nextPage = PEDIA_PAGE_ARTICLE;
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        topic = GetPreviousTopic(PEDIA_PAGE_INDEX);
        if (topic.Length() != 0) {
            m_currentTopic = topic;
            m_bIndexShown = false;
            m_nextPage = PEDIA_PAGE_INDEX;
        }
    }
    PlayMenuSound(MNS_Select);
}

// The article after m_currentTopic in alphabetical order (the first after the last), or where the next index page
// starts: a letter, or a title whose following titles start it.
String Pedia::GetNextTopic(int page) {
    String result;
    result.Clear();
    if (page == PEDIA_PAGE_ARTICLE) {
        String title;
        for (PediaTopic* topic = m_sortedTopics->m_next; topic != NULL; topic = topic->m_next) {
            title = topic->m_title;
            if (_stricmp(title.m_chars, m_currentTopic.m_chars) == 0) {
                PediaTopic* next = topic->m_next;
                if (next == NULL) {
                    next = m_sortedTopics->m_next;
                    if (next == NULL) {
                        break;
                    }
                }
                // Skip anything shorter than a title (an index letter), at most a thousand times.
                int tries = 0;
                while (next->m_title.Length() < 2 && ++tries <= 1000) {
                    next = next->m_next;
                    if (next == NULL) {
                        next = m_sortedTopics->m_next;
                        if (next == NULL) {
                            return result;
                        }
                    }
                }
                if (next->m_title.Length() > 1) {
                    result = next->m_title;
                }
                break;
            }
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        String letter;
        String start;
        String topicLetter;
        int capacity = GetTopicsPerColumn();
        PediaTopic* topic = m_sortedTopics->m_next;
        int count = 0;
        bool atLetter;
        start = m_currentTopic;
        letter.AssignChar(m_currentTopic.m_chars[0]);
        if (m_currentTopic.Length() == 1) {
            atLetter = true;
            count = m_letters.Find(letter.m_chars);
            while (_strnicmp(letter.m_chars, topic->m_title.m_chars, 1) > 0) {
                topic = topic->m_next;
                if (topic == NULL) {
                    letter.AssignChar(m_letters.m_chars[0]);
                    topic = m_sortedTopics;
                }
            }
            int skipped = m_letters.Find(letter.m_chars) - count;
            if (skipped < 0) {
                skipped += m_letterCount;
            }
            count = skipped + 1;
            start = topic->m_title;
        } else {
            atLetter = false;
            while (_stricmp(start.m_chars, topic->m_title.m_chars) != 0) {
                topic = topic->m_next;
            }
        }
        // Count the rows of the page from the start on: each title, and each letter heading passed.
        while (count != capacity) {
            topic = topic->m_next;
            if (topic == NULL) {
                topic = m_sortedTopics->m_next;
            }
            topicLetter.AssignChar(topic->m_title.m_chars[0]);
            if (_strnicmp(letter.m_chars, topicLetter.m_chars, 1) != 0) {
                atLetter = true;
                int from = m_letters.Find(letter.m_chars);
                _strupr(topicLetter.m_chars);
                int to = m_letters.Find(topicLetter.m_chars);
                int letters = to - from;
                if (letters < 0) {
                    letters += m_letterCount;
                }
                count += letters;
                letter = topicLetter;
                if (count > capacity) {
                    letter.AssignChar(m_letters.m_chars[(m_letterCount - count + to + capacity) %
                                      m_letterCount]);
                    count = capacity;
                } else if (count < capacity) {
                    count++;
                    start = topic->m_title;
                    atLetter = false;
                }
                continue;
            }
            atLetter = false;
            start = topic->m_title;
            count++;
        }
        if (atLetter) {
            result = letter;
        } else {
            result = FindTitle(start);
        }
    }
    return result;
}

// The article before m_currentTopic in alphabetical order (the last before the first), or where the index page
// before this one starts.
String Pedia::GetPreviousTopic(int page) {
    String result;
    result.Clear();
    if (page == PEDIA_PAGE_ARTICLE) {
        String title;
        String previous;
        previous.Clear();
        PediaTopic* topic = m_sortedTopics->m_next;
        while (topic != NULL) {
            title = topic->m_title;
            if (previous.Length() != 0 && _stricmp(title.m_chars, m_currentTopic.m_chars) == 0) {
                result = previous;
                break;
            }
            previous = topic->m_title;
            topic = topic->m_next;
            if (topic == NULL) {
                topic = m_sortedTopics->m_next;
            }
        }
    } else if (page == PEDIA_PAGE_INDEX) {
        String letter;
        String start;
        String pageLetter;
        int capacity = GetTopicsPerColumn();
        PediaTopic* first = m_sortedTopics->m_next;
        PediaTopic* last = first;
        while (last->m_next != NULL) {
            last = last->m_next;
        }
        PediaTopic* topic;
        bool atLetter;
        start = m_currentTopic;
        letter.AssignChar(m_currentTopic.m_chars[0]);
        pageLetter = letter;
        if (m_currentTopic.Length() == 1) {
            atLetter = true;
            topic = first;
            while (_strnicmp(letter.m_chars, topic->m_title.m_chars, 1) > 0) {
                topic = topic->m_next;
                if (topic == NULL) {
                    letter.AssignChar(m_letters.m_chars[0]);
                    topic = m_sortedTopics;
                }
            }
            if (topic->m_prev != m_sortedTopics) {
                topic = topic->m_prev;
            } else {
                topic = last;
            }
            letter.AssignChar(topic->m_title.m_chars[0]);
            _strupr(letter.m_chars);
            start = topic->m_title;
        } else {
            atLetter = false;
            topic = last;
            while (_stricmp(start.m_chars, topic->m_title.m_chars) != 0) {
                topic = topic->m_prev;
            }
        }
        // Walk back a page's rows: each title, and each letter heading passed.
        int remaining = capacity;
        if (remaining <= 0) {
            if (!atLetter) {
                goto atTitle;
            }
            goto atPageLetter;
        }
        do {
            topic = topic->m_prev;
            if (topic == m_sortedTopics) {
                topic = last;
            }
            if (_strnicmp(topic->m_title.m_chars, pageLetter.m_chars, 1) == 0) {
                if (--remaining == 0) {
                    goto atTitle;
                }
            } else {
                String fromLetter = pageLetter;
                _strupr(fromLetter.m_chars);
                int from = m_letters.Find(fromLetter.m_chars);
                String toLetter;
                toLetter.AssignChar(topic->m_title.m_chars[0]);
                _strupr(toLetter.m_chars);
                int letters = from - m_letters.Find(toLetter.m_chars);
                if (letters < 0) {
                    letters += m_letterCount;
                }
                while (remaining > 0 && letters > 0) {
                    remaining--;
                    from = (m_letterCount + from - 1) % m_letterCount;
                    letters--;
                    pageLetter.AssignChar(m_letters.m_chars[from]);
                }
                if (remaining == 0) {
                    goto atPageLetter;
                }
                if (--remaining == 0) {
                    goto atTitle;
                }
            }
        } while (remaining > 0);
    atTitle:
        result = FindTitle(topic->m_title);
        return result;
    atPageLetter:
        _strupr(pageLetter.m_chars);
        pageLetter.AssignChar(m_letters.m_chars[(m_letters.Find(pageLetter.m_chars, 1) + 1) % m_letterCount]);
        result = pageLetter;
    }
    return result;
}

void Pedia::ClearHistory() {
    for (int i = 0; i < PEDIA_HISTORY_SIZE; i++) {
        m_history[i].text.Clear();
        m_history[i].value = -1;
    }
    m_historyMove = -1;
    m_historyLast = -1;
    m_historyPos = -1;
    m_historyFirst = 0;
    m_bRecordHistory = true;
}

// Records the page opened after the current one in the history (dropping what was forward of it), unless a history
// move opened it. The ring's oldest entry goes when it is full.
void Pedia::PushHistory(String topic, int kind) {
    if (!m_bRecordHistory) {
        m_bRecordHistory = true;
    } else if (topic.Length() != 0 && kind != -1) {
        if ((m_historyLast != -1 && m_historyLast + 1 == m_historyFirst) ||
            (m_historyLast == PEDIA_HISTORY_SIZE - 1 && m_historyFirst == 0)) {
            m_historyFirst = (m_historyFirst + 1) % PEDIA_HISTORY_SIZE;
        }
        m_historyPos = (m_historyPos + 1) % PEDIA_HISTORY_SIZE;
        m_history[m_historyPos].Set(topic, kind);
        m_historyLast = m_historyPos;
    }
}

// After a history move: opens the entry it moved to and closes the page shown (an ePediaPage).
void Pedia::ApplyHistoryMove(int page) {
    if (m_historyMove != -1) {
        int kind = m_history[m_historyPos].value;
        m_currentTopic = m_history[m_historyPos].text;
        if (kind == PEDIA_HISTORY_ARTICLE) {
            m_nextPage = PEDIA_PAGE_ARTICLE;
        } else if (kind == PEDIA_HISTORY_LETTER || kind == PEDIA_HISTORY_INDEX_TITLE) {
            m_nextPage = PEDIA_PAGE_INDEX;
        }
        if (page == PEDIA_PAGE_ARTICLE) {
            m_bArticleShown = false;
            m_historyMove = -1;
            return;
        }
        if (page == PEDIA_PAGE_INDEX) {
            m_bIndexShown = false;
        }
        m_historyMove = -1;
    }
}

// Called, not inlined, by the navigation; only SortTopics has it inlined.
__declspec(noinline) bool IsListedTitle(String title) {
    if (title.Length() >= 1 && title.m_chars[title.Length() - 1] != PEDIA_TITLE_MARK) {
        return true;
    }
    return false;
}

void Pedia::HistoryForward() {
    if (m_historyPos != m_historyLast) {
        m_historyMove = 1;
        m_bRecordHistory = false;
        m_historyPos = (m_historyPos + 1) % PEDIA_HISTORY_SIZE;
        PlayMenuSound(MNS_Select);
    }
}

void Pedia::HistoryBack() {
    if (m_historyPos != m_historyFirst) {
        m_historyMove = 0;
        m_bRecordHistory = false;
        m_historyPos = (m_historyPos + PEDIA_HISTORY_SIZE - 1) % PEDIA_HISTORY_SIZE;
        PlayMenuSound(MNS_Select);
    }
}

// The mouse wheel: the article's scrollbar steps down (or up) steps times.
void Pedia::ScrollDown(int steps) {
    if (steps >= 1 && m_spScrollbar != NULL) {
        int step = m_spScrollbar->GetStep();
        for (; steps > 0; steps--) {
            m_spScrollbar->StepForward();
        }
        if (step != m_spScrollbar->GetStep()) {
            PlayMenuSound(MNS_MouseOver);
        }
    }
}

void Pedia::ScrollUp(int steps) {
    if (steps >= 1 && m_spScrollbar != NULL) {
        int step = m_spScrollbar->GetStep();
        for (; steps > 0; steps--) {
            m_spScrollbar->StepBack();
        }
        if (step != m_spScrollbar->GetStep()) {
            PlayMenuSound(MNS_MouseOver);
        }
    }
}

#endif // PIRATES_MODERN
