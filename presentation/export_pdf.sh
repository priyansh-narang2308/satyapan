#!/bin/zsh
# Exports SATYAPAN_PITCH_DECK.pptx to PDF with Keynote (macOS). Fonts are embedded in the PDF.
cd "${0:A:h}"; F=SATYAPAN_PITCH_DECK
# Install Inter for this export only, and never touch a font that is already there.
added=(); new=; trap '[[ -n $new ]] && kill $new; (( $#added )) && rm -f $added' EXIT
for f in $PWD/assets/fonts/*.ttf; do t=~/Library/Fonts/${f:t}; [[ -e $t ]] || { cp $f $t && added+=($t); }; done
# A separate copy of Keynote: one that is already open does not see the font, and may hold someone's work.
old=($(pgrep -x Keynote)); open -n -g -b com.apple.Keynote $PWD/$F.pptx --args -ApplePersistenceIgnoreState YES; sleep 5
for p in $(pgrep -x Keynote); do (( ${old[(Ie)$p]} )) || new=$p; done
[[ -n $new ]] || { echo "Keynote did not start"; exit 1; }
perl -e 'alarm 75; exec @ARGV' swift export_pdf.swift $new $PWD/$F.pdf || exit 1
strings -a $F.pdf | grep -q "Inter-Bold" || { echo "Inter is not in the PDF: the wrong font was used"; exit 1; }
