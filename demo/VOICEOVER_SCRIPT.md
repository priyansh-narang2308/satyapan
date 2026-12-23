# Voiceover script

Voice: Kokoro `af_heart`, speed 0.95. Respellings used only for speech are in `film/script.json`.

## 0:00.0 The problem

An invoice can look complete and still hide a costly mistake.
A blurred digit, a mismatched total, or a missing field can quietly become bad data downstream.

## 0:12.2 Satyapan

Satyapan is a GST invoice verification system, built to make those errors visible.
BharatGen's Patram 1.5 reads the page. Satyapan checks every reading against the document, and against itself.

## 0:28.5 Reading

This is the review desk. Every invoice here has been read by Patram.
It reads the whole page first, then goes back and reads each field on its own.
It finds the GSTINs, the dates and the amounts, and it interprets the line-item table.
A value is not just a number. It stays connected to every reading behind it.

## 0:50.1 Checking

Then come deterministic checks. The GSTIN check digit. The tax arithmetic. The total in figures, against the total in words.
Here, all three readings agree, and the arithmetic adds up.
But the figures say six lakh thirty-nine thousand. The words say six lakh forty-eight.
The invoice contradicts itself, so Satyapan keeps the contradiction visible, instead of quietly choosing a value.

## 1:17.4 A difficult scan

Now, a difficult case. A badly blurred scan.
Patram first reads the total as twenty-seven thousand, five hundred and forty.
So its OCR 3.0 mode reads that field alone, and then again on an enlarged half of the page. Now it ends in forty-four.
Neither is right. The arithmetic fails. And the words say forty-one.
One digit. Caught, before it became data.

## 1:43.2 Three outcomes

Every field ends in one of three ways. It is accepted, sent for review, or left open, because Satyapan abstains.
Here, the place of supply is not on the page. Patram says it doesn't know, and Satyapan leaves it empty.
And even a field that passes every check still waits for a person, until the frozen rules are certified on four hundred unseen invoices.

## 2:07.7 Results

We measured this on three hundred synthetic invoices, with blur, missing fields, conflicting totals and wrong documents.
On the five fields that can be cross-checked, one reading from Patram gave 241 answers that were wrong, or needed a person. Satyapan's rules would accept 1,005 values, and none of them were.
But the rules were chosen on this same data, so this is not proof. Unseen invoices and two new layouts are the real test.

## 2:38.7 Close

Satyapan connects every decision to evidence.
Patram reads the page. Satyapan checks the evidence, and knows when not to guess.
