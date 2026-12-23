#!/bin/zsh
# Exports SATYAPAN_PITCH_DECK.pptx to PDF with Keynote (macOS). Fonts are embedded in the PDF.
cd "${0:A:h}"; F=SATYAPAN_PITCH_DECK
open -g -b com.apple.Keynote $PWD/$F.pptx
perl -e 'alarm 80; exec @ARGV' osascript - $PWD/$F.pdf $F <<'A'
on run a
  tell application id "com.apple.Keynote"
    repeat 40 times
      delay 1
      repeat with d in documents
        if name of d starts with (item 2 of a) then
          delay 2
          export d to (POSIX file (item 1 of a)) as PDF with properties {PDF image quality:Best}
          close d saving no
          return "exported"
        end if
      end repeat
    end repeat
  end tell
  error "Keynote did not open the deck"
end run
A
