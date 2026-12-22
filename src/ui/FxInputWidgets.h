#ifndef UI_FXINPUTWIDGETS_H
#define UI_FXINPUTWIDGETS_H

#include <NiColor.h>
#include <NiMath.h>
#include <NiPoint3.h>
#include <NiRect.h>
#include <NiTArray.h>
#include <NiTPointerList.h>

#include "core/String.h"
#include "core/Utf8.h"
#include "game/GameTypes.h"
#include "ui/FFont.h"
#include "ui/FxCheckBox.h"
#include "ui/FxText.h"
#include "ui/FxWidgetBase.h"
#include "ui/FxWidgets.h"

class FFont;

// A list of text lines (the image names the class "FxListBox"), one selectable, scrolled by an optional scrollbar
// attached to it. Nothing in the game constructs one; FxDropDownBox uses one loaded with it. Field names provisional
// beyond what each reader shows.
class FxListBox : public FxWidget {
    NiDeclareRTTI;

public:
    FxListBox();  // CreateObject's
    virtual ~FxListBox();

    static NiObject* CreateObject();
    // The font by its file name, the area, colours and margins, the scrollbar, the selection and the lines.
    virtual void LoadBinary(NiStream& stream);
    virtual void LinkObject(NiStream& stream);
    virtual void SaveBinary(NiStream& stream);
    // Scrolls to the top and recolours the lines.
    virtual void PostLinkObject(NiStream& stream);
    // The scrollbar's steps scroll the list (a page for Page Up / Down, all of it for Home / End).
    virtual bool OnEvent(FxWidget* widget, int event, int arg1, int arg2);
    // The arrows scroll a line, Page Up / Down a page, Home / End all the way.
    virtual bool OnKey(int key, bool shift);

    // More lines than fit in the area.
    bool IsScrollable() const {
        return NiAbs(m_rect.m_top - m_rect.m_bottom) < m_items.GetEffectiveSize() * m_pFont->m_lineHeight;
    }
    // How many lines fit in the area.
    int GetVisibleLineCount() const {
        return (int)(NiAbs(m_rect.m_top - m_rect.m_bottom) / m_pFont->m_lineHeight);
    }
    // Whether a line at the position ends inside the area.
    __declspec(noinline) bool IsLineVisible(NiPoint3 position) const;
    // Where a line added now goes.
    NiPoint3 GetNextLinePosition() const;
    // Scrolls by lines (as far as it goes) and moves the scrollbar's thumb along.
    void ScrollUp(int lines);
    void ScrollDown(int lines);
    // Shows the lines from m_firstShown that fit, each at its place.
    void Layout();

    // Removes every line (detaching and unregistering them); the scrollbar is reset and hidden.
    void RemoveAll();
    // The text of the line (copied to buffer when it is not NULL; else its length is returned).
    int GetItemText(int index, char* buffer) const;
    // Makes the line the selected one (its colour changes).
    void Select(int index);
    // Adds a line of the text, in color (NULL: the list's text colour); id (unless negative) goes to the line's FxText.
    // Returns its index.
    int AddItem(const char* text, int id, const NiColorA* color);
    // A child scrollbar becomes the list's: its steps are the lines that do not fit (hidden when all fit), at the top.
    virtual void AttachWidget(FxWidget* child);
    // A click on a line selects it (FXE_Click and FXE_Select, or FXE_DoubleClick, with its index); the wheel
    // scrolls a line (FXE_WheelUp / Down when nothing to scroll). x, y are compared with interface units unscaled.
    virtual bool OnMouse(unsigned int x, unsigned int y, unsigned int flags);

    // Shows the scrollbar, its steps the lines that do not fit, when there are such lines.
    void UpdateScrollbar() {
        if (m_scrollbar != NULL && IsScrollable()) {
            m_scrollbar->SetAppCulled(false);
            int steps = m_items.GetEffectiveSize() - GetVisibleLineCount();
            m_scrollbar->SetStepCount(steps < 0 ? 0 : steps);
        }
    }

    NiRect<float> m_rect;      // the list's area (interface units, in the widget)
    NiColorA m_textColor;      // a line's colour
    NiColorA m_selectedColor;  // the selected line's
    float m_marginX;
    float m_marginY;
    int m_firstShown;          // the first line shown (scrolled past the ones before)
    FFont* m_pFont;
    FxText* m_selected;
    FxScrollbar* m_scrollbar;  // attached as a child (AttachWidget), or NULL
    NiTArray<FxText*> m_items;
    unsigned int m_loadedItemCount;  // LoadBinary's count of item links, for LinkObject
};

// A one-line text field (the image names the class "FxEditBox"): typed keys go into m_text, shown by an FxText child
// (masked with m_passwordChar when that is set), with a cursor widget after the text. Nothing in the game constructs
// one.
class FxEditBox : public FxWidget {
    NiDeclareRTTI;

public:
    FxEditBox();  // CreateObject's
    virtual ~FxEditBox();

    static NiObject* CreateObject();
    // The widget's data, a version (1.01), the area, the font by its file name, the text and cursor offsets (from
    // version 1.01 on) and the links of the text and the cursor.
    virtual void LoadBinary(NiStream& stream);
    // The text and the cursor; the cursor goes to the end of the text.
    virtual void LinkObject(NiStream& stream);
    virtual void SaveBinary(NiStream& stream);
    // Backspace / Delete / Home / End / the arrows edit and move; a key that makes a character the font has (or a
    // space or line break) is typed at the cursor; anything else goes to FxWidget::OnKey.
    virtual bool OnKey(int key, bool shift);
    // The cursor is shown (and placed again) while the box has the focus.
    virtual void SetFocus(bool focus);

    // Types c at the cursor (at the end: AppendChar).
    void InsertChar(char c);
    // Types c after the text.
    void AppendChar(char c);
    // Removes the character before the cursor; the last one left clears the box.
    void Backspace();
    // Removes the character at the cursor; the last one left clears the box.
    void DeleteChar();
    // Replaces the text (m_passwordChar for each character shown, when set); the FxText is made for the first text, and
    // the cursor goes to its end then.
    void SetText(const char* text);
    // Removes the text and its FxText; the cursor goes to the start.
    void Clear();
    // Puts the cursor at the position (kept inside the text) behind its character.
    void SetCursor(int position);
    // Whether the font can show c (a space and a line break always).
    bool IsPrintable(char c) const;
    // The character of a virtual key (MapVirtualKey's; letters lower case without shift), the digits and punctuation
    // shifted as on a US keyboard (0 for none).
    static char KeyToChar(int key, bool shift);
    // The shifted characters of the digit keys and of the punctuation keys (0 for none).
    static char ShiftDigit(char c);
    static char ShiftPunctuation(char c);

    // The length of the text shown.
    int GetTextLength() const {
        return m_pText != NULL ? Utf8::Count(m_text.m_chars, m_text.Length()) : 0;
    }

    int m_cursor;             // the cursor's position in the text (characters before it)
    NiRect<float> m_rect;     // the box's area: loaded and saved, read by nothing else
    NiPoint3 m_textOffset;    // the text is placed at this + (4, 0, -0.1)
    NiPoint3 m_cursorOffset;  // the cursor's place after the text (its x past the text's end + 2)
    FFont* m_pFont;
    FxText* m_pText;          // the text shown; NULL while the box is empty
    FxWidget* m_pCursor;      // shown while the box has the focus
    char m_passwordChar;      // shown for each character; 0: the text is shown as it is
    String m_text;            // the text typed
};

// A check box of a group (the image names the class "FxRadioButton"; its type record names FxWidget as the base,
// but the destructor ends in FxCheckBox's): checking it clears the others of its group.
class FxRadioButton : public FxCheckBox {
    NiDeclareRTTI;

public:
    FxRadioButton();  // CreateObject's
    virtual ~FxRadioButton() {
    }

    static NiObject* CreateObject();
    // FxCheckBox's data, a version (1.0) and the group (its count, then links).
    virtual void LoadBinary(NiStream& stream);
    virtual void LinkObject(NiStream& stream);
    virtual void SaveBinary(NiStream& stream);
    // The listener first; a click on it checks it.
    virtual bool OnEvent(FxWidget* widget, int event, int arg1, int arg2);

    // Checking clears the others of the group.
    void SetChecked(int checked);

    NiTPointerList<FxRadioButton*> m_group;  // the other buttons of its group
    unsigned int m_loadedGroupCount;         // LoadBinary's count of group links, for LinkObject
};

#endif
