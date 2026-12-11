# Citywide data audit

- Snapshot date: **2026-11-30** (local date the download began). All ages and windows are measured against it.
- Coverage base date: **2012-10-01** (HPD: the file starts from violations open on this date).
- Violation records staged: **11,489,052**; building records: **381,934** (Buildings_Subject_to_HPD_Jurisdiction_20261130.csv).
- "Open" and "closed" are the administrative statuses recorded in the snapshot. They are not evidence about the physical condition today.
- Every table below is also saved as `tables/<section>__<name>.csv`.

## Contents

1. [Integrity](#1-integrity)
2. [Coverage](#2-coverage)
3. [Date semantics](#3-date-semantics)
4. [Status semantics](#4-status-semantics)
5. [Reissued notices](#5-reissued-notices)
6. [Recurrence feasibility](#6-recurrence-feasibility)
7. [Condition categories](#7-condition-categories)
8. [Building file](#8-building-file)
9. [Join to the building file](#9-join-to-the-building-file)
10. [Rate denominators](#10-rate-denominators)
11. [Geography](#11-geography)
12. [Policy regime](#12-policy-regime)

## 1. Integrity

Row counts, identifiers and basic consistency of the staged violation records.

- Duplicate violation IDs across all boroughs: 0.
- Building IDs appearing under more than one borough: 0.
- BBL present on 11,478,945 records; first digit disagrees with the borough on 1,194; not ten digits on 1,182.

**Rows by borough against the download manifest**

| borough | staged_rows | manifest_rows | match | buildings_with_records | min_violationid | max_violationid |
|---|---|---|---|---|---|---|
| Manhattan | 2,178,570 | 2,178,570 | True | 30,369 | 1,125,036 | 19,495,486 |
| Bronx | 3,396,106 | 3,396,106 | True | 32,755 | 348,285 | 80,421,323 |
| Brooklyn | 4,325,537 | 4,325,537 | True | 101,331 | 929,104 | 80,421,324 |
| Queens | 1,395,215 | 1,395,215 | True | 64,232 | 124,007 | 19,495,435 |
| Staten Island | 193,624 | 193,624 | True | 10,059 | 110,971 | 19,495,379 |

**Missing values in fields every record should carry**

| field | missing |
|---|---|
| violationid | 0 |
| buildingid | 0 |
| boroid | 0 |
| class | 0 |
| inspectiondate | 0 |
| ordernumber | 0 |
| currentstatusid | 0 |
| currentstatus | 0 |
| violationstatus | 0 |
| currentstatusdate | 0 |

**Class by recorded status (all values present in the data)**

| class | violationstatus | records |
|---|---|---|
| A | Close | 1,928,598 |
| A | Open | 675,458 |
| B | Close | 3,968,291 |
| B | Open | 1,393,548 |
| C | Close | 2,055,023 |
| C | Open | 598,927 |
| I | Close | 586,421 |
| I | Open | 282,786 |

**Records with violation ID above 30,000,000**

The downloader paged by ID up to the maximum ID seen at the start; these are the records beyond the main ID range.

| violationid | boroid | buildingid | class | inspectiondate | approveddate | novissueddate | currentstatus | currentstatusdate |
|---|---|---|---|---|---|---|---|---|
| 80,421,323 | 2 | 108,749 | I | 2018-06-03 | 2015-11-02 |  | VIOLATION DISMISSED | 2018-07-29 |
| 80,421,324 | 3 | 227,067 | A | 2018-08-08 | 2018-08-10 | 2018-08-13 | VIOLATION DISMISSED | 2018-12-31 |

**Values that staging could not convert cleanly**

Empty means every date was a plain midnight timestamp and every number parsed.

| field | records | example |
|---|---|---|

_Section runtime: 35.9 s._

## 2. Coverage

Tests HPD's statement that the file starts from violations open on the base date, and measures how complete the most recent weeks are.


**Records by inspection year**

open_pct is the share of that year's records currently recorded open. Years before the base date hold only records that were still open on it.

| year | records | a | b | c | i | open | open_pct |
|---|---|---|---|---|---|---|---|
| 0217 | 1 | 0 | 0 | 1 | 0 | 0 | 0.00 |
| 0219 | 1 | 0 | 0 | 1 | 0 | 1 | 100.00 |
| 0800 | 1 | 0 | 0 | 1 | 0 | 0 | 0.00 |
| 1903 | 1 | 0 | 1 | 0 | 0 | 0 | 0.00 |
| 1909 | 6 | 2 | 3 | 1 | 0 | 6 | 100.00 |
| 1919 | 5 | 1 | 4 | 0 | 0 | 1 | 20.00 |
| 1930 | 3 | 0 | 3 | 0 | 0 | 3 | 100.00 |
| 1933 | 1 | 1 | 0 | 0 | 0 | 1 | 100.00 |
| 1939 | 2 | 1 | 1 | 0 | 0 | 0 | 0.00 |
| 1959 | 2 | 0 | 1 | 1 | 0 | 0 | 0.00 |
| 1960 | 11 | 3 | 8 | 0 | 0 | 11 | 100.00 |
| 1961 | 1 | 1 | 0 | 0 | 0 | 1 | 100.00 |
| 1963 | 7 | 4 | 1 | 2 | 0 | 3 | 42.90 |
| 1964 | 24 | 20 | 4 | 0 | 0 | 12 | 50.00 |
| 1965 | 21 | 20 | 1 | 0 | 0 | 8 | 38.10 |
| 1966 | 128 | 88 | 40 | 0 | 0 | 79 | 61.70 |
| 1967 | 176 | 116 | 60 | 0 | 0 | 133 | 75.60 |
| 1968 | 128 | 83 | 45 | 0 | 0 | 90 | 70.30 |
| 1969 | 95 | 62 | 33 | 0 | 0 | 63 | 66.30 |
| 1970 | 387 | 261 | 123 | 0 | 3 | 286 | 73.90 |
| 1971 | 375 | 243 | 128 | 4 | 0 | 259 | 69.10 |
| 1972 | 685 | 479 | 195 | 10 | 1 | 528 | 77.10 |
| 1973 | 893 | 516 | 272 | 104 | 1 | 584 | 65.40 |
| 1974 | 1,356 | 642 | 474 | 239 | 1 | 716 | 52.80 |
| 1975 | 2,881 | 1,481 | 1,094 | 305 | 1 | 1,666 | 57.80 |
| 1976 | 3,798 | 1,792 | 1,659 | 334 | 13 | 2,325 | 61.20 |
| 1977 | 2,704 | 1,117 | 1,235 | 327 | 25 | 1,439 | 53.20 |
| 1978 | 5,033 | 2,108 | 2,387 | 487 | 51 | 2,896 | 57.50 |
| 1979 | 6,665 | 2,909 | 3,164 | 494 | 98 | 3,739 | 56.10 |
| 1980 | 4,311 | 1,738 | 2,107 | 399 | 67 | 2,286 | 53.00 |
| 1981 | 5,137 | 2,002 | 2,486 | 590 | 59 | 2,954 | 57.50 |
| 1982 | 13,869 | 7,903 | 5,007 | 908 | 51 | 5,300 | 38.20 |
| 1983 | 16,011 | 6,335 | 8,153 | 1,430 | 93 | 8,721 | 54.50 |
| 1984 | 21,080 | 8,207 | 10,610 | 2,192 | 71 | 11,266 | 53.40 |
| 1985 | 25,826 | 8,107 | 14,678 | 2,990 | 51 | 13,542 | 52.40 |
| 1986 | 43,375 | 12,901 | 26,314 | 4,022 | 138 | 23,322 | 53.80 |
| 1987 | 51,246 | 14,433 | 31,650 | 5,042 | 121 | 26,539 | 51.80 |
| 1988 | 48,067 | 12,708 | 29,656 | 5,602 | 101 | 23,853 | 49.60 |
| 1989 | 47,172 | 11,836 | 28,438 | 6,843 | 55 | 22,321 | 47.30 |
| 1990 | 43,553 | 9,125 | 26,883 | 7,510 | 35 | 19,794 | 45.40 |
| 1991 | 37,186 | 7,309 | 22,670 | 7,176 | 31 | 15,828 | 42.60 |
| 1992 | 23,767 | 4,239 | 14,481 | 5,043 | 4 | 8,829 | 37.10 |
| 1993 | 20,528 | 3,334 | 12,503 | 4,686 | 5 | 7,795 | 38.00 |
| 1994 | 20,406 | 3,278 | 12,008 | 5,110 | 10 | 7,724 | 37.90 |
| 1995 | 20,256 | 3,213 | 12,127 | 4,906 | 10 | 7,563 | 37.30 |
| 1996 | 24,789 | 4,730 | 14,104 | 5,946 | 9 | 8,381 | 33.80 |
| 1997 | 33,208 | 7,857 | 18,328 | 7,001 | 22 | 11,246 | 33.90 |
| 1998 | 34,451 | 5,887 | 20,317 | 8,235 | 12 | 11,873 | 34.50 |
| 1999 | 44,420 | 8,819 | 25,951 | 9,640 | 10 | 15,547 | 35.00 |
| 2000 | 33,725 | 5,270 | 23,162 | 5,281 | 12 | 14,785 | 43.80 |
| 2001 | 41,651 | 7,436 | 28,608 | 5,572 | 35 | 17,697 | 42.50 |
| 2002 | 55,936 | 9,566 | 37,689 | 8,589 | 92 | 28,586 | 51.10 |
| 2003 | 49,210 | 8,017 | 33,513 | 7,593 | 87 | 23,248 | 47.20 |
| 2004 | 80,360 | 14,800 | 51,234 | 14,224 | 102 | 39,176 | 48.80 |
| 2005 | 107,745 | 21,775 | 65,964 | 19,853 | 153 | 44,521 | 41.30 |
| 2006 | 93,889 | 18,722 | 60,207 | 14,744 | 216 | 31,216 | 33.20 |
| 2007 | 96,409 | 14,986 | 65,098 | 15,966 | 359 | 31,174 | 32.30 |
| 2008 | 114,219 | 18,836 | 77,112 | 17,800 | 471 | 35,127 | 30.80 |
| 2009 | 130,045 | 22,911 | 86,684 | 19,923 | 527 | 37,164 | 28.60 |
| 2010 | 154,216 | 27,924 | 104,449 | 21,506 | 337 | 40,293 | 26.10 |
| 2011 | 197,245 | 38,207 | 131,094 | 27,414 | 530 | 40,852 | 20.70 |
| 2012 | 291,412 | 54,942 | 178,548 | 56,749 | 1,173 | 37,933 | 13.00 |
| 2013 | 379,724 | 67,425 | 221,229 | 89,443 | 1,627 | 39,300 | 10.30 |
| 2014 | 397,282 | 67,630 | 236,137 | 92,292 | 1,223 | 41,154 | 10.40 |
| 2015 | 550,311 | 95,145 | 250,045 | 90,911 | 114,210 | 59,566 | 10.80 |
| 2016 | 513,618 | 92,770 | 264,776 | 93,074 | 62,998 | 59,000 | 11.50 |
| 2017 | 557,204 | 124,699 | 285,328 | 97,529 | 49,648 | 71,215 | 12.80 |
| 2018 | 643,228 | 139,080 | 324,572 | 104,944 | 74,632 | 93,445 | 14.50 |
| 2019 | 671,537 | 147,089 | 288,794 | 168,200 | 67,454 | 107,716 | 16.00 |
| 2020 | 424,855 | 98,329 | 191,407 | 132,880 | 2,239 | 74,795 | 17.60 |

_6 more rows in the CSV._

**Evidence for the base-date floor, by borough**

If the file were a full history, closed records would carry status dates before the base date.

| borough | records | earliest_status_date_on_a_closed_record | closed_records_with_status_date_before_base | records_inspected_before_base | pct_of_records | open_records_inspected_before_base | open_records | pct_of_open_records |
|---|---|---|---|---|---|---|---|---|
| Manhattan | 2,178,570 | 2012-10-01 | 0 | 424,729 | 19.50 | 123,524 | 455,148 | 27.14 |
| Bronx | 3,396,106 | 2012-10-01 | 0 | 384,325 | 11.32 | 76,412 | 673,675 | 11.34 |
| Brooklyn | 4,325,537 | 2012-10-01 | 0 | 863,672 | 19.97 | 340,072 | 1,238,740 | 27.45 |
| Queens | 1,395,215 | 2012-10-01 | 0 | 250,147 | 17.93 | 125,829 | 511,353 | 24.61 |
| Staten Island | 193,624 | 2012-10-01 | 0 | 34,959 | 18.06 | 16,520 | 71,803 | 23.01 |
| All | 11,489,052 | 2012-10-01 | 0 | 1,957,832 | 17.04 | 682,357 | 2,950,719 | 23.13 |

**Records by inspection month since the base date**

Full monthly series is in the CSV (too long to print).

| month | records | a | b | c | i | open | buildings |
|---|---|---|---|---|---|---|---|

_170 more rows in the CSV._

**Records by inspection date, final 60 days before the snapshot**

Daily series is in the CSV. Use it to see where recent counts thin out.

| inspectiondate | records | a | b | c | i |
|---|---|---|---|---|---|

_59 more rows in the CSV._

**Days from inspection to approval, inspections 150 to 60 days before the snapshot**

A record is not published before approval, so this lag bounds how incomplete the last weeks are.

| lag | records | pct | cumulative_pct |
|---|---|---|---|
| 1: same day | 67,719 | 34.86 | 34.86 |
| 2: 1-3 days | 87,497 | 45.04 | 79.90 |
| 3: 4-7 days | 29,847 | 15.36 | 95.27 |
| 4: 8-14 days | 6,261 | 3.22 | 98.49 |
| 5: 15-30 days | 1,397 | 0.72 | 99.21 |
| 6: over 30 days | 1,537 | 0.79 | 100.00 |

_Section runtime: 38.0 s._

## 3. Date semantics

Decides which date can serve as the age basis, and explains dates that look out of order.


**Each date field**

Deadlines (certify-by, correct-by) can legitimately fall after the snapshot.

| field | present | missing | missing_pct | before_1960-01-01 | after_snapshot | min | max |
|---|---|---|---|---|---|---|---|
| inspectiondate | 11,489,052 | 0 | 0.00 | 23 | 0 | 0217-07-05 | 2026-11-29 |
| approveddate | 11,489,052 | 0 | 0.00 | 17 | 1 | 1913-02-06 | 9181-12-11 |
| originalcertifybydate | 10,612,431 | 876,621 | 7.63 | 0 | 122,694 | 1960-04-10 | 2027-03-16 |
| originalcorrectbydate | 10,612,393 | 876,659 | 7.63 | 0 | 91,590 | 1960-04-03 | 2027-03-02 |
| newcertifybydate | 96,470 | 11,392,582 | 99.16 | 0 | 330 | 1975-08-30 | 2027-03-09 |
| newcorrectbydate | 96,470 | 11,392,582 | 99.16 | 0 | 226 | 1975-08-16 | 2027-03-04 |
| certifieddate | 4,121,250 | 7,367,802 | 64.13 | 12 | 26 | 1702-06-09 | 9202-01-20 |
| novissueddate | 10,612,431 | 876,621 | 7.63 | 1 | 0 | 1959-04-27 | 2026-11-27 |
| currentstatusdate | 11,489,052 | 0 | 0.00 | 0 | 117 | 1961-10-03 | 9999-12-11 |

**Records whose dates are out of the expected order**

| check | records | pct_of_all |
|---|---|---|
| approved before inspection | 275,915 | 2.40 |
| notice issued before inspection | 27,267 | 0.24 |
| notice issued before approval | 2,145 | 0.02 |
| status date before inspection | 1,227 | 0.01 |
| certified before inspection | 25,270 | 0.22 |
| status date after snapshot | 117 | 0.00 |
| inspection after snapshot | 0 | 0.00 |

**Days from inspection to notice issue date, by notice type**

A reissued notice carries the date of the reissue, so its issue date says little about when the condition was seen.

| issue_date_minus_inspection_date | Original | Reissued |
|---|---|---|
| 0: before inspection | 27,267 | 0 |
| 1: same day | 523,167 | 11 |
| 2: 1-7 days | 8,469,422 | 212 |
| 3: 8-30 days | 597,629 | 331 |
| 4: 31-365 days | 170,237 | 3,629 |
| 5: over 1 year | 4,387 | 816,139 |

**Days from inspection to approval**

| approved_date_minus_inspection_date | inspected before base | inspected since base |
|---|---|---|
| 0: before inspection | 275,514 | 401 |
| 1: same day | 453,623 | 3,443,317 |
| 2: 1-7 days | 1,153,697 | 5,658,517 |
| 3: 8-30 days | 61,558 | 295,946 |
| 4: 31-365 days | 12,954 | 129,260 |
| 5: over 1 year | 486 | 3,779 |

**Missing notice issue date by class and status**

Shows whether 'issue date unavailable' is a data-quality problem or simply Class I.

| class | status | records | missing_issue_date | missing_pct |
|---|---|---|---|---|
| A | Close | 1,928,598 | 524 | 0.03 |
| A | Open | 675,458 | 1,129 | 0.17 |
| B | Close | 3,968,291 | 787 | 0.02 |
| B | Open | 1,393,548 | 3,301 | 0.24 |
| C | Close | 2,055,023 | 836 | 0.04 |
| C | Open | 598,927 | 2,225 | 0.37 |
| I | Close | 586,421 | 585,842 | 99.90 |
| I | Open | 282,786 | 281,977 | 99.71 |

**The ten earliest notice issue dates**

| violationid | boroid | class | inspectiondate | approveddate | novissueddate | novtype | violationstatus | currentstatusdate |
|---|---|---|---|---|---|---|---|---|
| 3,053,600 | 1 | B | 1964-05-13 | 1959-04-27 | 1959-04-27 | Original | Open | 1964-05-13 |
| 2,318,579 | 1 | I | 1978-05-23 | 1960-02-03 | 1960-02-03 | Original | Close | 2018-04-12 |
| 2,742,482 | 1 | I | 1977-09-27 | 1960-03-24 | 1960-03-24 | Original | Close | 2013-06-04 |
| 2,365,431 | 1 | I | 1987-04-27 | 1960-04-05 | 1960-04-05 | Original | Close | 2013-07-01 |
| 2,779,983 | 1 | I | 1977-09-28 | 1960-04-11 | 1960-04-11 | Original | Open | 2013-06-05 |
| 3,032,081 | 1 | I | 1978-10-12 | 1960-04-12 | 1960-04-12 | Original | Open | 2026-09-09 |
| 3,294,232 | 1 | I | 1977-08-01 | 1960-04-13 | 1960-04-13 | Original | Open | 2013-06-05 |
| 2,315,018 | 1 | I | 1978-12-11 | 1960-04-14 | 1960-04-14 | Original | Open | 2013-06-10 |
| 2,345,667 | 1 | I | 1979-06-26 | 1960-04-22 | 1960-04-22 | Original | Open | 2013-07-19 |
| 2,304,067 | 1 | I | 1978-11-21 | 1960-04-26 | 1960-04-26 | Original | Open | 2013-07-02 |

**Status dates before 1960 or after the snapshot (first 20)**

| violationid | boroid | class | inspectiondate | currentstatus | currentstatusdate |
|---|---|---|---|---|---|
| 12,160,043 | 3 | B | 2017-12-26 | NOV CERTIFIED LATE | 2028-01-13 |
| 13,168,376 | 4 | B | 2019-07-11 | NOV CERTIFIED LATE | 2090-11-19 |
| 13,241,996 | 2 | A | 2019-08-22 | NOV CERTIFIED LATE | 2099-12-13 |
| 14,062,768 | 3 | C | 2021-03-07 | NOV CERTIFIED LATE | 2100-10-04 |
| 14,062,769 | 3 | C | 2021-03-07 | NOV CERTIFIED LATE | 2100-10-04 |
| 12,534,415 | 3 | A | 2018-08-16 | NOV CERTIFIED LATE | 2108-09-07 |
| 12,534,416 | 3 | A | 2018-08-16 | NOV CERTIFIED LATE | 2108-09-07 |
| 12,534,417 | 3 | A | 2018-08-16 | NOV CERTIFIED LATE | 2108-09-07 |
| 12,534,418 | 3 | A | 2018-08-16 | NOV CERTIFIED LATE | 2108-09-07 |
| 13,056,882 | 2 | C | 2019-05-07 | NOV CERTIFIED LATE | 2109-05-22 |
| 11,491,193 | 2 | C | 2016-11-06 | NOV CERTIFIED LATE | 2160-11-17 |
| 11,562,491 | 3 | A | 2016-12-07 | NOV CERTIFIED LATE | 2170-02-27 |
| 11,562,494 | 3 | A | 2016-12-07 | NOV CERTIFIED LATE | 2170-02-27 |
| 11,562,495 | 3 | A | 2016-12-07 | NOV CERTIFIED LATE | 2170-02-27 |
| 11,562,498 | 3 | A | 2016-12-07 | NOV CERTIFIED LATE | 2170-02-27 |
| 11,859,960 | 3 | C | 2017-07-02 | NOV CERTIFIED LATE | 2170-07-12 |
| 5,156,470 | 3 | A | 2004-10-18 | NOV SENT OUT | 2198-05-31 |
| 13,565,413 | 3 | B | 2020-01-24 | NOV CERTIFIED LATE | 2202-02-22 |
| 13,565,414 | 3 | B | 2020-01-24 | NOV CERTIFIED LATE | 2202-02-22 |
| 11,069,462 | 1 | A | 2016-01-11 | NOV CERTIFIED LATE | 2217-01-26 |

_Section runtime: 66.8 s._

## 4. Status semantics

Shows what the two-valued status hides, and how much of the open total is old backlog.

- Detailed statuses that appear under both Open and Close: 17. The detailed status alone does not determine the open/closed flag.

**Detailed current status within open and closed**

| status | status_id | current_status | records | pct_of_status | a | b | c | i |
|---|---|---|---|---|---|---|---|---|
| Close | 19 | VIOLATION CLOSED | 5,119,560 | 59.96 | 990,961 | 2,594,319 | 1,509,771 | 24,509 |
| Close | 9 | VIOLATION DISMISSED | 3,358,320 | 39.33 | 924,822 | 1,344,626 | 527,214 | 561,658 |
| Close | 11 | VIOLATION WILL BE REINSPECTED | 56,999 | 0.67 | 12,159 | 27,239 | 17,361 | 240 |
| Close | 22 | FIRST NO ACCESS TO RE- INSPECT VIOLATION | 2,684 | 0.03 | 497 | 1,743 | 438 | 6 |
| Close | 23 | SECOND NO ACCESS TO RE-INSPECT VIOLATION | 209 | 0.00 | 31 | 134 | 44 | 0 |
| Close | 49 | LEAD DOCS SUBMITTED, ACCEPTABLE | 152 | 0.00 | 0 | 53 | 99 | 0 |
| Close | 21 | NOT COMPLIED WITH | 139 | 0.00 | 55 | 66 | 17 | 1 |
| Close | 4 | NOV CERTIFIED LATE | 85 | 0.00 | 26 | 41 | 18 | 0 |
| Close | 2 | NOV SENT OUT | 64 | 0.00 | 14 | 34 | 16 | 0 |
| Close | 8 | FALSE CERTIFICATION | 36 | 0.00 | 23 | 10 | 3 | 0 |
| Close | 50 | LEAD DOCS SUBMITTED, NOT ACCEPTABLE | 33 | 0.00 | 0 | 4 | 29 | 0 |
| Close | 3 | NOV CERTIFIED ON TIME | 26 | 0.00 | 8 | 9 | 9 | 0 |
| Close | 1 | VIOLATION OPEN | 13 | 0.00 | 2 | 10 | 1 | 0 |
| Close | 27 | INFO NOV SENT OUT | 7 | 0.00 | 0 | 0 | 0 | 7 |
| Close | 28 | INVALID CERTIFICATION | 3 | 0.00 | 0 | 1 | 2 | 0 |
| Close | 10 | CIV14 MAILED | 2 | 0.00 | 0 | 2 | 0 | 0 |
| Close | 47 | NOTICE OF ISSUANCE SENT TO TENANT | 1 | 0.00 | 0 | 0 | 1 | 0 |
| Open | 2 | NOV SENT OUT | 1,720,504 | 58.31 | 526,701 | 928,431 | 265,274 | 98 |
| Open | 22 | FIRST NO ACCESS TO RE- INSPECT VIOLATION | 314,808 | 10.67 | 47,611 | 184,899 | 80,258 | 2,040 |
| Open | 27 | INFO NOV SENT OUT | 278,673 | 9.44 | 0 | 0 | 0 | 278,673 |
| Open | 21 | NOT COMPLIED WITH | 243,637 | 8.26 | 56,015 | 122,686 | 63,746 | 1,190 |
| Open | 47 | NOTICE OF ISSUANCE SENT TO TENANT | 78,584 | 2.66 | 4,876 | 6,325 | 67,383 | 0 |
| Open | 4 | NOV CERTIFIED LATE | 68,194 | 2.31 | 6,354 | 37,931 | 23,905 | 4 |
| Open | 20 | DEFECT LETTER ISSUED | 68,071 | 2.31 | 138 | 20,237 | 47,134 | 562 |
| Open | 28 | INVALID CERTIFICATION | 50,028 | 1.70 | 10,328 | 26,131 | 13,569 | 0 |
| Open | 10 | CIV14 MAILED | 41,097 | 1.39 | 7,731 | 24,463 | 8,903 | 0 |
| Open | 11 | VIOLATION WILL BE REINSPECTED | 22,723 | 0.77 | 2,809 | 10,108 | 9,696 | 110 |
| Open | 3 | NOV CERTIFIED ON TIME | 16,918 | 0.57 | 5,790 | 7,429 | 3,699 | 0 |
| Open | 23 | SECOND NO ACCESS TO RE-INSPECT VIOLATION | 11,870 | 0.40 | 2,383 | 7,068 | 2,332 | 87 |
| Open | 8 | FALSE CERTIFICATION | 10,845 | 0.37 | 1,805 | 5,139 | 3,901 | 0 |
| Open | 7 | CERTIFICATION POSTPONMENT DENIED | 9,593 | 0.33 | 955 | 5,908 | 2,730 | 0 |
| Open | 6 | CERTIFICATION POSTPONMENT GRANTED | 7,413 | 0.25 | 858 | 3,525 | 3,030 | 0 |
| Open | 1 | VIOLATION OPEN | 5,899 | 0.20 | 1,054 | 2,748 | 2,082 | 15 |
| Open | 50 | LEAD DOCS SUBMITTED, NOT ACCEPTABLE | 1,100 | 0.04 | 0 | 228 | 872 | 0 |
| Open | 24 | VIOLATION REOPEN | 391 | 0.01 | 45 | 176 | 163 | 7 |
| Open | 49 | LEAD DOCS SUBMITTED, ACCEPTABLE | 332 | 0.01 | 0 | 87 | 245 | 0 |
| Open | 9 | VIOLATION DISMISSED | 22 | 0.00 | 2 | 15 | 5 | 0 |
| Open | 19 | VIOLATION CLOSED | 15 | 0.00 | 2 | 13 | 0 | 0 |
| Open | 36 | COMPLIED IN ACCESS AREA | 2 | 0.00 | 1 | 1 | 0 | 0 |

**How closed records were closed, by borough**

| borough | closed | dismissed | dismissed_pct | violation_closed | violation_closed_pct |
|---|---|---|---|---|---|
| Manhattan | 1,723,422 | 626,527 | 36.35 | 1,081,742 | 62.77 |
| Bronx | 2,722,431 | 1,065,235 | 39.13 | 1,636,131 | 60.10 |
| Brooklyn | 3,086,797 | 1,204,011 | 39.01 | 1,862,085 | 60.32 |
| Queens | 883,862 | 422,178 | 47.77 | 459,417 | 51.98 |
| Staten Island | 121,821 | 40,391 | 33.16 | 80,200 | 65.83 |

**Open records by age band and class (counts)**

| age_of_open_record | A | B | C | I | all |
|---|---|---|---|---|---|
| 1: under 90 days | 38,395 | 95,838 | 59,250 | 62,234 | 255,717 |
| 2: 90-364 days | 94,836 | 139,351 | 79,205 | 1,926 | 315,318 |
| 3: 1 to under 5 years | 246,476 | 383,377 | 226,668 | 139,382 | 995,903 |
| 4: 5 years or more, since base date | 159,141 | 344,051 | 121,520 | 76,712 | 701,424 |
| 6: inspected before base date | 136,610 | 430,931 | 112,284 | 2,532 | 682,357 |

**Open records by age band and class (percent of each class)**

| age_of_open_record | A | B | C | I | all |
|---|---|---|---|---|---|
| 1: under 90 days | 5.70 | 6.90 | 9.90 | 22.00 | 8.70 |
| 2: 90-364 days | 14.00 | 10.00 | 13.20 | 0.70 | 10.70 |
| 3: 1 to under 5 years | 36.50 | 27.50 | 37.80 | 49.30 | 33.80 |
| 4: 5 years or more, since base date | 23.60 | 24.70 | 20.30 | 27.10 | 23.80 |
| 6: inspected before base date | 20.20 | 30.90 | 18.70 | 0.90 | 23.10 |

**Open records that carry a certification date; rent-impairing flag**

An owner certification on an open record means 'open' is not the same as 'no action recorded'.

| class | open | open_with_certified_date | pct_of_open | rent_impairing | rent_impairing_open |
|---|---|---|---|---|---|
| A | 675,458 | 47,049 | 6.97 | 21,416 | 2,804 |
| B | 1,393,548 | 160,644 | 11.53 | 374,024 | 88,973 |
| C | 598,927 | 99,219 | 16.57 | 393,665 | 73,366 |
| I | 282,786 | 11 | 0.00 | 0 | 0 |

_Section runtime: 44.9 s._

## 5. Reissued notices

Establishes whether reissued notices inflate counts, and whether exact duplicate rows exist.

- 5,483,146 notices; records per notice: median 1, 90th percentile 4, 99th 10, maximum 435. Notices spanning more than one building: 55; mixing Original and Reissued: 10.

**Notice type by class**

| notice_type | class | records | open | open_pct |
|---|---|---|---|---|
| (no notice) | A | 1,653 | 1,129 | 68.30 |
| (no notice) | B | 4,088 | 3,301 | 80.70 |
| (no notice) | C | 3,061 | 2,225 | 72.70 |
| (no notice) | I | 867,819 | 281,977 | 32.50 |
| Original | A | 2,384,919 | 580,296 | 24.30 |
| Original | B | 4,856,358 | 1,170,263 | 24.10 |
| Original | C | 2,549,564 | 549,374 | 21.50 |
| Original | I | 1,268 | 749 | 59.10 |
| Reissued | A | 217,484 | 94,033 | 43.20 |
| Reissued | B | 501,393 | 219,984 | 43.90 |
| Reissued | C | 101,325 | 47,328 | 46.70 |
| Reissued | I | 120 | 60 | 50.00 |

**Share of records that are reissued, by era**

| era | records | reissued | reissued_pct |
|---|---|---|---|
| inspected before base | 1,957,832 | 733,291 | 37.45 |
| inspected since base | 9,531,220 | 87,031 | 0.91 |

**Groups of records identical in building, date, order, apartment, story and description**

'Surplus' is how many records would vanish if each group were counted once. Identical text includes the location wording, so these describe the same condition at the same spot.

| composition | groups | records | surplus_records | groups_spanning_notices | groups_all_open | groups_all_closed | largest_group |
|---|---|---|---|---|---|---|---|
| all original | 25,954 | 53,180 | 27,226 | 8,464 | 6,256 | 19,164 | 34 |
| all reissued | 1,867 | 3,770 | 1,903 | 118 | 875 | 982 | 4 |
| includes records without a notice | 614 | 1,454 | 840 | 3 | 89 | 487 | 14 |
| original and reissued mixed | 36 | 76 | 40 | 36 | 3 | 30 | 3 |

**Largest exact-duplicate groups (look these up to judge them)**

| buildingid | inspectiondate | ordernumber | apartment | records | reissued | original | notices | open | example_violationid |
|---|---|---|---|---|---|---|---|---|---|
| 249,568 | 2023-05-03 | 556 | 4B | 34 | 0 | 34 | 17 | 0 | 16,011,533 |
| 85,938 | 2020-01-24 | 616 | 6 | 21 | 0 | 21 | 12 | 0 | 13,584,617 |
| 85,938 | 2020-01-24 | 616 | 6 | 21 | 0 | 21 | 12 | 0 | 13,584,618 |
| 183,916 | 2020-06-25 | 554 | 1C | 19 | 0 | 19 | 2 | 0 | 13,727,375 |
| 218,222 | 2021-03-11 | 617 | B11 | 18 | 0 | 18 | 7 | 0 | 14,071,425 |
| 218,222 | 2021-03-11 | 617 | B11 | 18 | 0 | 18 | 7 | 0 | 14,071,424 |
| 1,013,182 | 2026-11-18 | 672 |  | 18 | 0 | 18 | 18 | 18 | 19,401,903 |
| 85,938 | 2020-01-24 | 556 | 6 | 16 | 0 | 16 | 6 | 0 | 13,620,602 |
| 85,938 | 2020-01-24 | 556 | 6 | 15 | 0 | 15 | 4 | 0 | 13,611,080 |
| 38,153 | 2016-10-26 | 780 |  | 14 |  |  | 0 | 0 | 11,458,411 |
| 38,153 | 2017-11-06 | 780 |  | 14 |  |  | 0 | 0 | 12,055,734 |
| 38,153 | 2018-10-10 | 780 |  | 14 |  |  | 0 | 0 | 12,636,458 |
| 38,153 | 2015-10-09 | 780 |  | 13 |  |  | 0 | 0 | 10,925,428 |
| 92,735 | 2021-09-20 | 616 | 1 | 13 | 0 | 13 | 4 | 0 | 14,696,317 |
| 92,735 | 2021-09-20 | 616 | 1 | 13 | 0 | 13 | 4 | 0 | 14,696,313 |

**Fifty reissued records for manual review (deterministic sample)**

In the CSV only.

| violationid | buildingid | class | inspectiondate | novissueddate | novid | ordernumber | apartment | violationstatus | currentstatus | currentstatusdate | novdescription |
|---|---|---|---|---|---|---|---|---|---|---|---|

_50 more rows in the CSV._

_Section runtime: 216.5 s._

## 6. Recurrence feasibility

Tests whether the apartment and order-number fields can support a repeated-findings measure for Class B and C records inspected since the base date.


**Apartment and story fields by class**

A record without an apartment usually concerns a public area or the whole building.

| class | records | with_apartment | apartment_pct | with_story | story_pct |
|---|---|---|---|---|---|
| A | 2,604,056 | 1,354,822 | 52.00 | 1,976,607 | 75.90 |
| B | 5,361,839 | 4,367,331 | 81.50 | 5,074,562 | 94.60 |
| C | 2,653,950 | 1,920,450 | 72.40 | 2,550,247 | 96.10 |
| I | 869,207 | 1,346 | 0.20 | 20,736 | 2.40 |

**Most common apartment values that do not look like a unit number**

96.21% of records with an apartment use a conventional unit label (15,864 distinct values in all).

| apartment | records |
|---|---|
| BSMT | 17,846 |
| 2NDFLO | 17,018 |
| 2NDFL | 14,558 |
| 1STFLO | 14,457 |
| 1STFL | 12,034 |
| BASEME | 10,432 |
| PH | 7,677 |
| 2FLOOR | 6,324 |
| 1FLOOR | 6,002 |
| 2FLR | 5,994 |
| 1FLR | 5,706 |
| BB | 4,561 |
| PVT | 4,465 |
| BLDG | 3,640 |
| 3RDFL | 3,281 |
| AA | 2,648 |
| GROUND | 2,644 |
| 3RDFLO | 2,632 |
| CC | 2,324 |
| BSMNT | 2,315 |

**Same building, apartment and order number: on how many distinct dates?**

Class B and C, inspected since the base date. A group is one building + apartment + order number.

| scope | distinct_dates | groups | groups_pct | records | records_pct |
|---|---|---|---|---|---|
| apartment recorded | 1 date | 1,957,171 | 72.62 | 2,324,368 | 44.97 |
| apartment recorded | 2 dates | 421,401 | 15.64 | 1,039,029 | 20.10 |
| apartment recorded | 3 dates | 153,949 | 5.71 | 581,404 | 11.25 |
| apartment recorded | 4-5 dates | 105,354 | 3.91 | 587,232 | 11.36 |
| apartment recorded | 6+ dates | 57,302 | 2.13 | 637,094 | 12.32 |
| no apartment recorded | 1 date | 305,574 | 63.47 | 348,201 | 26.84 |
| no apartment recorded | 2 dates | 78,830 | 16.37 | 185,840 | 14.32 |
| no apartment recorded | 3 dates | 34,095 | 7.08 | 123,600 | 9.53 |
| no apartment recorded | 4-5 dates | 29,676 | 6.16 | 160,757 | 12.39 |
| no apartment recorded | 6+ dates | 33,264 | 6.91 | 479,055 | 36.92 |

**Consecutive findings in the same group, by gap and status of the earlier one**

'Closed before the later inspection' is the only pattern consistent with a newly documented finding after an administrative closure. It still does not prove the condition returned.

| scope / status of earlier finding | 1: within 30 days | 2: 31-180 days | 3: 181-365 days | 4: over 1 year | all |
|---|---|---|---|---|---|
| apartment recorded / earlier finding closed before the later inspection | 1,616 | 67,612 | 96,898 | 431,605 | 597,731 |
| apartment recorded / earlier finding closed on or after the later inspection | 226,015 | 255,890 | 66,574 | 83,317 | 631,796 |
| apartment recorded / earlier finding still recorded open at snapshot | 68,823 | 95,506 | 40,000 | 71,634 | 275,963 |
| no apartment recorded / earlier finding closed before the later inspection | 1,511 | 43,820 | 49,497 | 148,690 | 243,518 |
| no apartment recorded / earlier finding closed on or after the later inspection | 110,819 | 88,264 | 21,776 | 25,540 | 246,399 |
| no apartment recorded / earlier finding still recorded open at snapshot | 23,912 | 24,208 | 11,256 | 22,000 | 81,376 |

**Order numbers most often found on three or more dates in one apartment**

If broad repair orders dominate, order number alone cannot define 'the same condition'.

| order | groups | records | example_description |
|---|---|---|---|
| 508 | 45,874 | 381,228 | § 27-2005 ADM CODE REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES AND PAINT IN A UNIFORM COLOR THE WINDOW R |
| 568 | 27,711 | 135,215 | HMC ADM CODE: § 27-2017.4 ABATE THE INFESTATION CONSISTING OF ROACHES IN THE ENTIRE APARTMENT LOCATED AT APT 1 |
| 501 | 26,216 | 180,494 | § 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE GLASS PANE AT BUILDING ENTRANCE DOOR |
| 569 | 26,106 | 129,097 | HMC ADM CODE: § 27-2017.4 ABATE THE INFESTATION CONSISTING OF MICE IN THE ENTIRE APARTMENT LOCATED AT APT 1, 1 |
| 702 | 24,761 | 104,408 | § 27-2045(B)(1)(A) HMC, § 12-01, § 12-03 RCNY REPAIR, REPLACE OR PROVIDE AN APPROVED AND OPERATIONAL SMOKE DET |
| 502 | 23,148 | 164,682 | § 27-2005 ADM CODE PROPERLY REPAIR WITH SIMILAR MATERIAL THE BROKEN OR DEFECTIVE MASONRY STUCCO AT ALL EXTERIO |
| 1503 | 22,080 | 91,744 | § 27-2045(B)(1)(B) HMC, § 12-06, § 12-07, § 12-09 RCNY REPAIR, REPLACE OR PROVIDE AN APPROVED AND OPERATIONAL  |
| 583 | 20,084 | 123,184 | § 27-2026, 2027 HMC: PROPERLY REPAIR THE SOURCE AND ABATE THE EVIDENCE OF A WATER LEAK AT CEILING IN THE BATHR |
| 550 | 14,198 | 83,901 | § 27-2017.3 HMC: TRACE AND REPAIR THE SOURCE AND ABATE THE VISIBLE MOLD CONDITION... LESS THAN 10 SQFT AT NORT |
| 530 | 11,455 | 44,252 | § 27-2005, 27-2007, 27-2041.1 HMC, §238, § 309; § 107 (2) ( C) MDL AND 28 RCNY §25-171: REPLACE OR REPAIR THE  |
| 790 | 11,211 | 45,359 | § 27-2043.1 HMC INSTALL THE MISSING OR REPAIR/REPLACE THE DEFECTIVE WINDOW GUARD(S) IN ACCORDANCE WITH THE SPE |
| 670 | 6,990 | 32,688 | § 27-2031 ADM CODE PROVIDE HOT WATER AT ALL HOT WATER FIXTURES IN THE ENTIRE APARTMENT LOCATED AT APT 2, 2nd S |
| 579 | 6,499 | 29,295 | § 27-2026 ADM CODE REPAIR THE LEAKY AND/OR DEFECTIVE FAUCETS AT WASHBASIN IN THE BATHROOM LOCATED AT APT 2D, 1 |
| 510 | 5,525 | 23,804 | § 27-2005 ADM CODE & 309 M/D LAW ABATE THE NUISANCE CONSISTING OF SCALDING HOT WATER ABOVE 130 DEGREES IN THE  |
| 505 | 5,522 | 28,556 | § 27-2005 ADM CODE REPLACE WITH NEW THE BROKEN OR DEFECTIVE MISSING PANIC BAR AT FIRE EXIT DOOR IN FIRE STAIR  |

_Section runtime: 73.1 s._

## 7. Condition categories

Go/no-go for building condition categories from order numbers instead of keyword matching.

- 400 distinct order numbers. The top 25 cover 75.36% of records, the top 50 88.96%, the top 100 97.18% and the top 150 99.25%.
- 106 order numbers are issued in more than one class (largest class under 99% of their records); they hold 57.54% of all records. A category scheme must keep class separate.

**The 150 most common order numbers**

The example is the most recent record's description; the glossary text is from an unofficial transcription.

| order | records | pct | cumulative_pct | main_class | main_class_pct | a | b | c | i | open | since_base | section_cited | glossary_text_unofficial | example_description |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 508 | 1,042,520 | 9.07 | 9.07 | B | 76.90 | 139,264 | 802,216 | 101,038 | 2 | 208,170 | 849,837 | 2005 | § 27-2005 ADM CODE REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES AND PAINT IN A UNIFORM COLOR | § 27-2005 ADM CODE REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES AND PAINT IN A UNIFORM COLOR THE WINDOW RECESS AT WEST AT PUBLIC HALL S |
| 780 | 843,154 | 7.34 | 16.41 | I | 100.00 | 0 | 0 | 0 | 843,154 | 273,259 | 843,154 | 2107 | §27-2107 ADM CODE OWNER FAILED TO FILE A VALID REGISTRATION STATEMENT WITH THE DEPARTMENT AS REQUIRED BY ADM CODE §27-20 | §27-2107 ADM CODE OWNER FAILED TO FILE A VALID REGISTRATION STATEMENT WITH THE DEPARTMENT AS REQUIRED BY ADM CODE §27-2097 AND IS THEREFORE  |
| 501 | 733,913 | 6.39 | 22.80 | B | 71.30 | 99,466 | 523,640 | 110,804 | 3 | 162,131 | 601,114 | 2005 | § 27-2005 ADM CODE PROPERLY REPAIR THE BROKEN OR DEFECTIVE | § 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE GLASS PANE AT BUILDING ENTRANCE DOOR |
| 502 | 733,438 | 6.38 | 29.18 | B | 75.30 | 110,556 | 552,267 | 70,615 | 0 | 158,347 | 616,766 | 2005 | § 27-2005 ADM CODE PROPERLY REPAIR WITH SIMILAR MATERIAL THE BROKEN OR DEFECTIVE | § 27-2005 ADM CODE PROPERLY REPAIR WITH SIMILAR MATERIAL THE BROKEN OR DEFECTIVE MASONRY STUCCO AT ALL EXTERIOR WALLS AT ALL STORIES |
| 556 | 577,385 | 5.03 | 34.21 | A | 100.00 | 577,364 | 14 | 7 | 0 | 108,663 | 473,459 | 2013 | § 27-2013 ADM CODE PAINT WITH LIGHT COLORED PAINT TO THE SATISFACTION OF THIS DEPARTMENT | § 27-2013 ADM CODE PAINT WITH LIGHT COLORED PAINT TO THE SATISFACTION OF THIS DEPARTMENT ALL WALLS AND CEILINGS IN THE ENTIRE APARTMENT LOCA |
| 1507 | 522,968 | 4.55 | 38.76 | A | 100.00 | 522,968 | 0 | 0 | 0 | 184,130 | 522,968 |  |  | (A) § HMC:FILE ANNUAL BEDBUG REPORT IN ACCORDANCE WITH HPD RULE AS DESCRIBED ON THE BACK OF THIS NOTICE OF VIOLATION OR AS DESCRIBED ON HPD |
| 530 | 440,204 | 3.83 | 42.59 | C | 77.20 | 21 | 100,365 | 339,818 | 0 | 72,078 | 403,409 | 2005 | § 27-2005, 2007 ADM CODE ARRANGE AND MAKE SELF-CLOSING THE DOORS | § 27-2005, 27-2007, 27-2041.1 HMC, §238, § 309; § 107 (2) ( C) MDL AND 28 RCNY §25-171: REPLACE OR REPAIR THE SELF-CLOSING DOORS THAT IS MIS |
| 550 | 377,149 | 3.28 | 45.88 | B | 56.10 | 124,418 | 211,727 | 41,004 | 0 | 94,026 | 348,735 | 2017.3 | § 27-2005 HMC:TRACE AND REPAIR THE SOURCE AND ABATE THE NUISANCE CONSISTING OF MOLD ... | § 27-2017.3 HMC: TRACE AND REPAIR THE SOURCE AND ABATE THE VISIBLE MOLD CONDITION... LESS THAN 10 SQFT AT NORTH WALL IN THE BATHROOM LOCATED |
| 702 | 372,519 | 3.24 | 49.12 | B | 100.00 | 0 | 372,519 | 0 | 0 | 72,981 | 303,426 | 2045 | § 27-2045 ADM CODE REPAIR OR REPLACE THE SMOKE DETECTOR | § 27-2045(B)(1)(A) HMC, § 12-01, § 12-03 RCNY REPAIR, REPLACE OR PROVIDE AN APPROVED AND OPERATIONAL SMOKE DETECTING DEVICE, INSTALLED IN AC |
| 583 | 342,162 | 2.98 | 52.10 | B | 75.70 | 30,132 | 259,132 | 52,881 | 17 | 60,961 | 338,979 | 2026 | § 27-2026, 2027 HMC: PROPERLY REPAIR THE SOURCE AND ABATE THE EVIDENCE OF A WATER LEAK | § 27-2026, 2027 HMC: PROPERLY REPAIR THE SOURCE AND ABATE THE EVIDENCE OF A WATER LEAK AT CEILING IN THE BATHROOM LOCATED AT APT 5G, 4th STO |
| 1503 | 304,810 | 2.65 | 54.75 | B | 100.00 | 0 | 304,809 | 1 | 0 | 68,468 | 294,615 | 2045 | § 27-2046.1 HMC: REPAIR OR REPLACE THE CARBON MONOXIDE DETECTING DEVICE(S). | § 27-2045(B)(1)(B) HMC, § 12-06, § 12-07, § 12-09 RCNY REPAIR, REPLACE OR PROVIDE AN APPROVED AND OPERATIONAL CARBON MONOXIDE DETECTING DEVI |
| 568 | 302,922 | 2.64 | 57.39 | C | 77.10 | 0 | 69,295 | 233,627 | 0 | 88,338 | 290,754 | 2017.4 | § 27-2018 ADMIN. CODE: ABATE THE NUISANCE CONSISTING OF ROACHES | HMC ADM CODE: § 27-2017.4 ABATE THE INFESTATION CONSISTING OF ROACHES IN THE ENTIRE APARTMENT LOCATED AT APT 1D, 1st STORY, 2nd APARTMENT FR |
| 569 | 279,930 | 2.44 | 59.82 | C | 69.30 | 0 | 85,946 | 193,984 | 0 | 72,400 | 263,242 | 2017.4 | § 27-2018 ADMIN. CODE: ABATE THE NUISANCE CONSISTING OF MICE | HMC ADM CODE: § 27-2017.4 ABATE THE INFESTATION CONSISTING OF MICE IN THE ENTIRE APARTMENT LOCATED AT APT 1, 1st STORY, 1st APARTMENT FROM N |
| 510 | 275,403 | 2.40 | 62.22 | C | 50.80 | 7,270 | 128,139 | 139,992 | 2 | 61,175 | 171,307 | 2005 | § 27-2005 ADM CODE & 309 M/D LAW ABATE THE NUISANCE CONSISTING OF | § 27-2005 ADM CODE & 309 M/D LAW ABATE THE NUISANCE CONSISTING OF SCALDING HOT WATER ABOVE 130 DEGREES IN THE ENTIRE APARTMENT LOCATED AT AP |
| 505 | 231,281 | 2.01 | 64.23 | B | 63.10 | 24,126 | 145,864 | 61,289 | 2 | 29,474 | 172,760 | 2005 | § 27-2005 ADM CODE REPLACE WITH NEW THE BROKEN OR DEFECTIVE | § 27-2005 ADM CODE REPLACE WITH NEW THE BROKEN OR DEFECTIVE MISSING PANIC BAR AT FIRE EXIT DOOR IN FIRE STAIR ''A'' AT 1ST STORY |
| 506 | 177,906 | 1.55 | 65.78 | B | 63.20 | 42,310 | 112,354 | 23,239 | 3 | 39,565 | 121,835 | 2005 | § 27-2005 ADM CODE REPLACE WITH NEW THE MISSING | § 27-2005 ADM CODE REPLACE WITH NEW THE MISSING SAFETY CAPS AT ELECTRICAL OUTLET AT SOUTH WALL AT BASEMENT LEVEL AT PUBLIC HALL STAIRS |
| 617 | 154,787 | 1.35 | 67.13 | C | 100.00 | 0 | 0 | 154,787 | 0 | 41,190 | 115,000 | 2056.6 | § 27-2056.6 ADM CODE - CORRECT THE LEAD-BASED PAINT HAZARD - PAINT THAT TESTED POSITIVE FOR LEAD CONTENT AND THAT IS PEE | § 27-2056.6 ADM CODE - CORRECT THE LEAD-BASED PAINT HAZARD - PAINT THAT TESTED POSITIVE FOR LEAD CONTENT AND THAT IS PEELING OR ON A DETERIO |
| 579 | 144,385 | 1.26 | 68.39 | B | 84.00 | 13,813 | 121,291 | 9,280 | 1 | 25,140 | 118,115 | 2026 | § 27-2026 ADM CODE REPAIR THE LEAKY AND/OR DEFECTIVE FAUCETS | § 27-2026 ADM CODE REPAIR THE LEAKY AND/OR DEFECTIVE FAUCETS AT WASHBASIN IN THE BATHROOM LOCATED AT APT 2D, 1st STORY, 2nd APARTMENT FROM W |
| 790 | 130,308 | 1.13 | 69.52 | C | 100.00 | 0 | 0 | 130,308 | 0 | 11,386 | 125,960 | 2043.1 | § 27-2043.1 HMC INSTALL THE MISSING OR REPAIR/REPLACE THE DEFECTIVE WINDOW GUARD(S) IN ACCORDANCE WITH THE SPECIFICATION | § 27-2043.1 HMC INSTALL THE MISSING OR REPAIR/REPLACE THE DEFECTIVE WINDOW GUARD(S) IN ACCORDANCE WITH THE SPECIFICATIONS OF THE NEW YORK CI |
| 670 | 129,295 | 1.13 | 70.64 | C | 99.40 | 1 | 799 | 128,495 | 0 | 23,334 | 113,199 | 2031 | § 27-2031 ADM CODE PROVIDE HOT WATER AT ALL HOT WATER FIXTURES | § 27-2031 ADM CODE PROVIDE HOT WATER AT ALL HOT WATER FIXTURES IN THE ENTIRE APARTMENT LOCATED AT APT 2, 2nd STORY, 1st APARTMENT FROM WEST  |
| 529 | 125,870 | 1.10 | 71.74 | A | 87.10 | 109,620 | 16,250 | 0 | 0 | 23,231 | 93,939 | 2005 | § 27-2005 ADM CODE REFIT | § 27-2005 HMC: REFIT ENTRANCE DOOR IN THE 3rd ROOM FROM NORTH AT WEST LOCATED AT APT 2W, 2nd STORY, 1st APARTMENT FROM WEST AT NORTH , SECT |
| 672 | 109,713 | 0.95 | 72.70 | C | 100.00 | 0 | 0 | 109,713 | 0 | 27,657 | 91,888 | 2033 | § 27-2033 ADM CODE PROVIDE READY ACCESS TO BUILDINGS HEATING SYSTEM | § 27-2033 ADM CODE PROVIDE READY ACCESS TO BUILDINGS HEATING SYSTEM DOOR LOCKED AT CELLAR AT BOILER ROOM |
| 507 | 108,900 | 0.95 | 73.64 | B | 82.20 | 1 | 89,495 | 19,404 | 0 | 24,754 | 95,279 | 2005 | § 27-2005 ADM CODE REPAIR THE ROOF SO THAT IT WILL NOT LEAK | § 27-2005 ADM CODE REPAIR THE ROOF SO THAT IT WILL NOT LEAK OVER THE CEILING AT 2nd PUBLIC HALL BULKHEAD FROM EAST, 6th STORY, SECTION ''A'' |
| 808 | 99,419 | 0.87 | 74.51 | B | 79.00 | 12,121 | 78,492 | 8,806 | 0 | 60,508 | 62,813 | 2005 | § 27-2005 ADMIN. CODE: REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES AND PAINT IN UNIFORM COLOR | § 27-2005 ADMIN. CODE: REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES AND PAINT IN UNIFORM COLOR AT NORTH AND SOUTH WALLS IN THE 4th ROOM |
| 1502 | 98,228 | 0.85 | 75.36 | B | 100.00 | 0 | 98,228 | 0 | 0 | 26,863 | 44,653 | 2046.1 | § 27-2046.1, 2046.2 HMC: PROVIDE AN APPROVED AND OPERATIONAL CARBON MONOXIDE DETECTING DEVICE, INSTALLED IN ACCORDANCE W | § 27-2046.1, 2046.2 HMC: PROVIDE AN APPROVED AND OPERATIONAL CARBON MONOXIDE DETECTING DEVICE, INSTALLED IN ACCORDANCE WITH APPLICABLE LAW A |
| 509 | 97,711 | 0.85 | 76.21 | B | 75.10 | 16,940 | 73,364 | 7,406 | 1 | 20,218 | 71,301 | 2005 | § 27-2005 ADM CODE PROPERLY SECURE THE LOOSE | § 27-2005 ADM CODE PROPERLY SECURE THE LOOSE RADIATOR COVER AT NORTH IN THE 3rd ROOM FROM EAST LOCATED AT APT 3F, 3rd STORY, 2nd APARTMENT F |
| 554 | 94,716 | 0.82 | 77.04 | A | 100.00 | 94,711 | 0 | 5 | 0 | 15,390 | 77,910 | 2005 | § 27-2005 ADM CODE PAINT METAL IN ACCORDANCE WITH DEPT. REGULATION | § 27-2005 ADM CODE PAINT METAL IN ACCORDANCE WITH DEPT. REGULATION HYDRONIC BASEBOARD HEATER COVER AT SOUTH WALL AT BASEMENT LEVEL AT PUBLIC |
| 539 | 90,321 | 0.79 | 77.82 | B | 100.00 | 1 | 90,320 | 0 | 0 | 14,999 | 76,642 | 2005 | § 27-2005, 2007 ADM CODE AND DEPT. RULES AND REGULATIONS. REMOVE THE ENCUMBRANCE OBSTRUCTING EGRESS FROM FIRE ESCAPES | § 27-2005, 2007 ADM CODE AND DEPT. RULES AND REGULATIONS. REMOVE THE ENCUMBRANCE OBSTRUCTING EGRESS FROM FIRE ESCAPES CONSISTING OF HOUSEHOL |
| 616 | 88,843 | 0.77 | 78.60 | C | 100.00 | 0 | 0 | 88,843 | 0 | 14,482 | 68,565 | 2056.6 | § 27-2056.6 ADM CODE - CORRECT THE LEAD-BASED PAINT HAZARD - PRESUMED LEAD PAINT THAT IS PEELING OR ON A DETERIORATED SU | § 27-2056.6 ADM CODE - CORRECT THE LEAD-BASED PAINT HAZARD - PRESUMED LEAD PAINT THAT IS PEELING OR ON A DETERIORATED SUBSURFACE USING WORK  |
| 538 | 85,733 | 0.75 | 79.34 | B | 100.00 | 4 | 85,727 | 2 | 0 | 23,941 | 68,710 | 2005 | § 27-2005, 2007 ADM CODE REMOVE ALL ENCUMBRANCES CONSISTING OF | § 27-2005, 2007 ADM CODE REMOVE ALL ENCUMBRANCES CONSISTING OF HOUSEHOLD STORAGE AT PUBLIC HALL STAIRS, 1st STORY |
| 566 | 72,719 | 0.63 | 79.98 | B | 100.00 | 15 | 72,703 | 1 | 0 | 19,341 | 12,166 | 2021.4 | § 27-2018 ADM CODE ABATE THE NUISANCE CONSISTING OF VERMIN | 566 (B) 27-2021.4 HMC: ABATE THE NUISANCE CONSISTING OF PESTS. EVIDENCE OF FLIES IN THE ENTIRE APARTMENT LOCATED AT APT 3M, 3rd STORY, 3rd A |
| 526 | 70,897 | 0.62 | 80.59 | C | 74.20 | 0 | 18,324 | 52,573 | 0 | 15,606 | 48,139 | 2005 | § 27-2005, 2007 ADM CODE REMOVE THE ILLEGAL FASTENING | § 27-2005, 2007 ADM CODE REMOVE THE ILLEGAL FASTENING SLIDEBOLT CAPABLE OF PADLOCK AT VESTIBULE DOOR , 1st STORY |
| 801 | 70,833 | 0.62 | 81.21 | B | 78.70 | 9,610 | 55,778 | 5,445 | 0 | 44,023 | 41,657 | 2005 | § 27-2005 ADMIN. CODE: PROPERLY REPAIR THE BROKEN OR DEFECTIVE | § 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE MECHANICAL VENTILATION SYSTEM AT CEILING IN THE BATHROOM LOCATED AT APT 2F |
| 500 | 67,758 | 0.59 | 81.80 | A | 100.00 | 67,758 | 0 | 0 | 0 | 19,438 | 67,758 |  | § 26-1103 ADMIN. CODE: POST AND MAINTAIN A PROPER NOTICE ON WALL OF THE ENTRANCE STORY IN ENGLISH AND SPANISH ON THE AVA | § 26-1103 ADMIN. CODE: POST AND MAINTAIN A PROPER NOTICE ON WALL OF THE ENTRANCE STORY IN ENGLISH AND SPANISH ON THE AVAILABILITY OF THE AGE |
| 1506 | 63,253 | 0.55 | 82.35 | A | 100.00 | 63,253 | 0 | 0 | 0 | 18,724 | 63,253 | 2005 | § 27-2005 HMC: Post, in a form approved by the commissioner, and maintain a notice in a common area of the building rega | § 27-2005 HMC: POST, IN A FORM APPROVED BY THE COMMISSIONER, AND MAINTAIN A NOTICE IN A COMMON AREA OF THE BUILDING REGARDING THE PROCEDURES |
| 742 | 57,881 | 0.50 | 82.85 | C | 79.00 | 0 | 12,165 | 45,716 | 0 | 11,574 | 52,049 | 2070 | § 27-2070 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF GAS TO THE FIXTURES | § 27-2070 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF GAS TO THE FIXTURES AT GAS RANGE IN THE KITCHEN LOCATED AT APT 2, 1st STORY, 1st APARTMENT  |
| 671 | 57,521 | 0.50 | 83.36 | C | 100.00 | 0 | 0 | 57,521 | 0 | 21,398 | 42,743 | 2033 | § 27-2033 ADM CODE POST NOTICE, IN FORM APPROVED BY THE DEPARTMENT, STATING THE NAME AND LOCATION OF THE PERSON DESIGNAT | § 27-2033 ADM CODE POST NOTICE, IN FORM APPROVED BY THE DEPARTMENT, STATING THE NAME AND LOCATION OF THE PERSON DESIGNATED BY THE OWNER TO H |
| 552 | 56,133 | 0.49 | 83.84 | B | 81.60 | 5,527 | 45,811 | 4,794 | 1 | 13,544 | 41,000 | 2010 | § 27-2010, 2011, 2012 ADM CODE REMOVE THE ACCUMULATION OF REFUSE AND/OR RUBBISH AND MAINTAIN IN A CLEAN CONDITION THE | § 27-2010, 2011, 2012 ADM CODE REMOVE THE ACCUMULATION OF REFUSE AND/OR RUBBISH AND MAINTAIN IN A CLEAN CONDITION THE FLOOR AT PUBLIC HALL,  |
| 666 | 56,111 | 0.49 | 84.33 | C | 100.00 | 0 | 0 | 56,111 | 0 | 8,716 | 55,481 | 2029 | § 27-2029 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF HEAT FOR THE APARTMENT | § 27-2029 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF HEAT FOR THE APARTMENT IN THE ENTIRE APARTMENT LOCATED AT APT 4D, 4th STORY, 1st APARTMENT  |
| 802 | 55,117 | 0.48 | 84.81 | B | 78.10 | 7,409 | 43,030 | 4,678 | 0 | 32,765 | 35,284 | 2005 | § 27-2005 ADMIN. CODE: PROPERLY REPAIR WITH SIMILAR MATERIAL THE BROKEN OR DEFECTIVE | § 27-2005 ADMIN. CODE: PROPERLY REPAIR WITH SIMILAR MATERIAL THE BROKEN OR DEFECTIVE CERAMIC FLOOR TILES IN THE KITCHEN LOCATED AT APT 1, 1s |

_110 more rows in the CSV._

**Code sections cited by the top order numbers**

Shows how coarse code sections are compared with order numbers.

| section_27_ | records | pct_of_top_orders |
|---|---|---|
| 2005 | 4,978,852 | 43.66 |
| 2107 | 843,154 | 7.39 |
| 2045 | 795,216 | 6.97 |
| 2026 | 753,482 | 6.61 |
| (none found) | 729,563 | 6.40 |
| 2017.4 | 657,594 | 5.77 |
| 2013 | 632,679 | 5.55 |
| 2017.3 | 377,149 | 3.31 |
| 2056.6 | 261,847 | 2.30 |
| 2033 | 167,234 | 1.47 |
| 2031 | 158,222 | 1.39 |
| 2043.1 | 139,669 | 1.22 |
| 2046.1 | 98,228 | 0.86 |
| 2021.4 | 88,470 | 0.78 |
| 2010 | 76,607 | 0.67 |
| 2029 | 69,324 | 0.61 |
| 2070 | 61,674 | 0.54 |
| 2104 | 58,795 | 0.52 |
| 2024 | 56,722 | 0.50 |
| 2037 | 51,448 | 0.45 |

_Section runtime: 18.4 s._

## 8. Building file

Profiles Buildings Subject to HPD Jurisdiction. legalclassa is the number of apartments; legalclassb is the number of rooms without private bath and kitchen. They are different units and are not added together.

- 1,841 active buildings have rooms (legalclassb) but no apartments; they hold 155,817 rooms. A per-apartment rate is undefined for them.
- 5,048 tax lots hold more than one active building (21,966 buildings; up to 248 on one lot). Joining by lot instead of building ID would merge them.

**Record status by life cycle**

| recordstatus | lifecycle | buildings | apartments |
|---|---|---|---|
| Active | Building | 351,550 | 3,020,451 |
| Active | Land | 3,238 | 3,046 |
| Active | UnderConstruction | 427 | 461 |
| Active | Planned | 9 | 3 |
| Active | Demolished | 1 | 0 |
| Inactive | Building | 12,255 | 10,679 |
| Inactive | Demolished | 10,669 | 47,733 |
| Inactive | Land | 1,733 | 3,989 |
| Inactive | Planned | 509 | 3,092 |
| Inactive | UnderConstruction | 19 | 185 |
| Inactive | Undetermined | 3 | 12 |
| Pending | Building | 1,493 |  |
| Pending | Planned | 14 | 270 |
| Pending | Land | 9 |  |
| Pending | UnderConstruction | 5 | 17 |

**Active buildings by number of apartments (legalclassa)**

registered_pct is the share with a registration ID. Low registration among 1-2 unit homes means they enter the file through contact with HPD, not through a census of housing.

| apartments | buildings | buildings_pct | apartment_units | units_pct | class_b_rooms | buildings_with_class_b_rooms | registered_pct | nycha_buildings |
|---|---|---|---|---|---|---|---|---|
| 0: missing | 662 | 0.19 |  | 0.00 | 4,179 | 34 | 5.30 | 5 |
| 1: zero | 13,908 | 3.96 | 0 | 0.00 | 151,638 | 1,807 | 13.00 | 21 |
| 2: 1-2 | 177,758 | 50.56 | 306,208 | 10.14 | 33,489 | 1,826 | 25.30 | 157 |
| 3: 3-5 | 87,954 | 25.02 | 298,448 | 9.88 | 5,530 | 303 | 89.00 | 15 |
| 4: 6-9 | 27,312 | 7.77 | 190,610 | 6.31 | 3,782 | 149 | 99.40 | 46 |
| 5: 10-19 | 14,570 | 4.14 | 197,006 | 6.52 | 3,516 | 72 | 99.70 | 74 |
| 6: 20-49 | 16,208 | 4.61 | 499,727 | 16.54 | 5,485 | 65 | 99.90 | 347 |
| 7: 50-99 | 8,217 | 2.34 | 564,585 | 18.69 | 3,899 | 44 | 99.90 | 597 |
| 8: 100+ | 4,961 | 1.41 | 963,867 | 31.91 | 4,485 | 47 | 99.80 | 605 |

**Active buildings and apartments by borough**

| borough | buildings | buildings_3plus | apartments | apartments_in_3plus | pct_of_apartments_in_3plus |
|---|---|---|---|---|---|
| Manhattan | 35,860 | 27,704 | 946,051 | 940,368 | 99.40 |
| Bronx | 46,022 | 22,242 | 518,205 | 480,112 | 92.60 |
| Brooklyn | 138,572 | 73,203 | 904,166 | 794,181 | 87.80 |
| Queens | 110,287 | 34,397 | 592,547 | 472,489 | 79.70 |
| Staten Island | 20,809 | 1,676 | 59,482 | 27,093 | 45.50 |

**Management program (active buildings)**

| managementprogram | buildings | apartments | buildings_3plus |
|---|---|---|---|
| PVT | 348,400 | 2,762,857 | 156,624 |
| NYCHA | 1,867 | 144,372 | 1,684 |
| M-L (STATE) | 456 | 62,074 | 356 |
| M-L (NRF CITY) | 230 | 34,781 | 223 |
| LOFT LAW | 194 | 1,441 | 112 |
| CENTRAL MGT | 186 | 2,295 | 77 |
| M-L (RF CITY) | 141 | 11,918 | 93 |
| ALT MGT | 26 | 380 | 23 |
| 7A | 26 | 196 | 24 |
| HPD O SITE | 13 | 80 | 4 |
| DRES | 8 | 9 | 1 |
| UNDEFINED | 1 |  |  |
| LOW INCOME RENT | 1 | 48 | 1 |
| DRES RES PRO | 1 | 0 | 0 |

**Building class (active buildings), by apartments**

| building_class | buildings | apartments |
|---|---|---|
| HEREAFTER ERECTED CLASS A | 42,524 | 1,516,595 |
| NEW LAW TENEMENT | 42,594 | 685,634 |
| NOT AVAILABLE | 130,910 | 226,838 |
| OLD  LAW TENEMENT | 24,894 | 209,744 |
| 2 FAMILY HOUSE | 47,587 | 95,348 |
| HEREAFTER CONVERTED CLASS A | 16,538 | 85,795 |
| HERETOFORE CONVERTED CLASS A | 19,116 | 85,428 |
| COMMERCIAL ALTERED CLASS A | 1,479 | 47,166 |
| HERETOFORE ERECTED EXISTING CLASS A | 307 | 24,901 |
| 1 FAMILY HOUSE | 16,761 | 19,707 |
| PD GARDEN/MASONETTE | 2,123 | 4,243 |
| HEREAFTER ERECTED CLASS B | 679 | 2,945 |
| JOINT RESIDENTIAL/ARTISTS | 281 | 2,352 |
| CONVERTED NEW LAW TENEMENT | 145 | 1,856 |
| CONVERTED OLD LAW TENEMENT | 138 | 1,764 |
| HERETOFORE CONVERTED CLASS B | 1,732 | 1,755 |
| HERETOFORE ERECTED EXISTING CLASS B | 273 | 1,677 |
| CONVERTED DWELLING | 162 | 1,268 |
| TEMPORARY CERTIFICATE OF OCCUPANCY | 77 | 1,125 |
| GP GARDEN | 489 | 976 |

_Section runtime: 1.6 s._

## 9. Join to the building file

Match rates on building ID, and what kinds of buildings the violation records belong to.


**Buildings with violation records that are missing from the building file**

The building file used here was downloaded on the snapshot date.

| borough | buildings_with_records | unmatched_buildings | unmatched_pct | records | records_in_unmatched | records_pct | open_bc_in_unmatched | borough_disagrees |
|---|---|---|---|---|---|---|---|---|
| Manhattan | 30,369 | 39 | 0.13 | 2,178,570 | 456 | 0.02 | 122 | 0 |
| Bronx | 32,755 | 38 | 0.12 | 3,396,106 | 394 | 0.01 | 85 | 0 |
| Brooklyn | 101,331 | 65 | 0.06 | 4,325,537 | 372 | 0.01 | 113 | 0 |
| Queens | 64,232 | 68 | 0.11 | 1,395,215 | 276 | 0.02 | 145 | 0 |
| Staten Island | 10,059 | 20 | 0.20 | 193,624 | 300 | 0.15 | 51 | 0 |

**Where violation records land**

Groups 6 and 7 together are the provisional population for per-apartment rates.

| building_group | buildings_with_records | records | records_pct | open | open_bc | open_bc_pct | open_c | open_c_pct | open_c_inspected_last_5_years | pct |
|---|---|---|---|---|---|---|---|---|---|---|
| 1: not in building file | 230 | 1,798 | 0.02 | 786 | 516 | 0.03 | 133 | 0.02 | 67 | 0.02 |
| 2: inactive or pending record | 2,940 | 45,187 | 0.39 | 433 | 288 | 0.01 | 76 | 0.01 | 8 | 0.00 |
| 3: active, not a standing building | 385 | 4,645 | 0.04 | 3,710 | 2,906 | 0.15 | 713 | 0.12 | 358 | 0.10 |
| 4: active, no apartments recorded | 2,944 | 79,866 | 0.70 | 30,847 | 18,549 | 0.93 | 5,064 | 0.85 | 2,093 | 0.57 |
| 5: active, 1-2 apartments | 84,006 | 1,063,006 | 9.25 | 604,556 | 425,436 | 21.35 | 79,275 | 13.24 | 27,500 | 7.53 |
| 6: active, 3+ apartments, NYCHA | 436 | 2,651 | 0.02 | 2,062 | 1,460 | 0.07 | 170 | 0.03 | 0 | 0.00 |
| 7: active, 3+ apartments, other | 147,805 | 10,291,899 | 89.58 | 2,308,325 | 1,543,320 | 77.46 | 513,496 | 85.74 | 335,397 | 91.78 |

**Unmatched buildings with the most records**

| buildingid | boroid | records | open | open_bc |
|---|---|---|---|---|
| 912,070 | 5 | 218 | 29 | 25 |
| 7,893 | 1 | 113 | 8 | 8 |
| 957,733 | 2 | 94 | 20 | 15 |
| 822,621 | 3 | 70 | 15 | 12 |
| 108,739 | 2 | 69 | 11 | 7 |
| 804,682 | 1 | 56 | 2 | 2 |
| 11,811 | 1 | 53 | 29 | 28 |
| 495,373 | 4 | 44 | 4 | 2 |
| 122,144 | 2 | 36 | 0 | 0 |
| 12,630 | 1 | 31 | 30 | 12 |

_Section runtime: 0.4 s._

## 10. Rate denominators

Compares candidate eligible populations and tests how sensitive per-apartment rates are to small buildings.


**Candidate eligible populations**

'Last 5 years' counts open Class C records inspected within five years of the snapshot.

| population | buildings | apartments | pct_buildings_with_no_record_at_all | pct_buildings_with_no_open_c | pct_of_all_open_bc_captured | pct_of_all_open_c_captured | open_c_per_100_apartments | open_c_last_5y_per_100_apartments |
|---|---|---|---|---|---|---|---|---|
| active, 1+ apartments | 336,980 | 3,020,451 | 31.10 | 75.00 | 98.90 | 99.00 | 19.63 | 12.01 |
| active, 3+ apartments | 159,222 | 2,714,243 | 6.90 | 62.60 | 77.50 | 85.80 | 18.92 | 12.36 |
| active, 3+ apartments, excluding NYCHA | 157,538 | 2,570,089 | 6.20 | 62.30 | 77.50 | 85.70 | 19.98 | 13.05 |
| active, 6+ apartments | 71,268 | 2,415,795 | 4.20 | 46.30 | 58.60 | 67.20 | 16.67 | 11.82 |
| active, 1-2 apartments (for contrast) | 177,758 | 306,208 | 52.70 | 86.10 | 21.40 | 13.20 | 25.89 | 8.98 |

**Borough rates over active buildings with 3+ apartments**

Compare the ratio-of-sums rate with the mean of building rates: the mean is pulled up by small buildings, which is why building rates are not averaged.

| borough | buildings | apartments | open_c | open_c_per_100 | open_c_last_5y | open_c_last_5y_per_100 | mean_of_building_rates_last_5y | open_bc_last_5y | open_bc_last_5y_per_100 |
|---|---|---|---|---|---|---|---|---|---|
| Manhattan | 27,704 | 940,368 | 98,413 | 10.47 | 62,116 | 6.61 | 12.45 | 160,232 | 17.04 |
| Bronx | 22,242 | 480,112 | 161,490 | 33.64 | 123,093 | 25.64 | 37.91 | 305,773 | 63.69 |
| Brooklyn | 73,203 | 794,181 | 188,799 | 23.77 | 107,999 | 13.60 | 16.73 | 283,193 | 35.66 |
| Queens | 34,397 | 472,489 | 60,738 | 12.85 | 38,921 | 8.24 | 11.60 | 95,144 | 20.14 |
| Staten Island | 1,676 | 27,093 | 4,226 | 15.60 | 3,268 | 12.06 | 16.54 | 8,824 | 32.57 |
| All | 159,222 | 2,714,243 | 513,666 | 18.92 | 335,397 | 12.36 | 17.83 | 853,166 | 31.43 |

**Open Class C (inspected in the last 5 years) per 100 apartments, by building size**

If the upper percentiles fall steeply with size, the highest building rates are produced by small denominators.

| apartments | buildings | apartment_units | pct_buildings_at_zero | band_rate_per_100 | building_rate_p50 | p90 | p99 | max | buildings_at_100_or_more |
|---|---|---|---|---|---|---|---|---|---|
| 3-5 | 87,954 | 298,448 | 89.90 | 16.69 | 0.00 | 20.00 | 375.00 | 5,766.70 | 4,105 |
| 6-9 | 27,312 | 190,610 | 73.70 | 23.32 | 0.00 | 62.50 | 371.40 | 2,611.10 | 1,884 |
| 10-19 | 14,570 | 197,006 | 61.40 | 21.37 | 0.00 | 60.00 | 262.50 | 2,154.50 | 839 |
| 20-49 | 16,208 | 499,727 | 45.20 | 20.06 | 3.60 | 56.20 | 230.00 | 945.00 | 737 |
| 50-99 | 8,217 | 564,585 | 41.20 | 12.16 | 2.30 | 37.00 | 123.20 | 582.40 | 142 |
| 100+ | 4,961 | 963,867 | 53.60 | 3.13 | 0.00 | 9.70 | 61.60 | 185.00 | 13 |

**Top 50 buildings by count against top 50 by rate, at different minimum sizes**

The top 50 by count have a median of 49 apartments (range 3-917). Measure: open Class C inspected in the last 5 years.

| minimum_apartments | buildings_in_pool | in_both_top_50 | median_apartments_in_rate_top_50 | smallest | largest | median_open_c_in_rate_top_50 |
|---|---|---|---|---|---|---|
| 3 | 159,222 | 6 | 4 | 3 | 16 | 78 |
| 6 | 71,268 | 10 | 7 | 6 | 40 | 85 |
| 10 | 43,956 | 18 | 16 | 10 | 51 | 129 |
| 20 | 29,386 | 18 | 27 | 20 | 55 | 134 |

**Fifteen buildings with the most open Class C records (last 5 years)**

A list for checking the data, not a ranking of buildings.

| buildingid | borough | address | apartments | open_c_last_5y | per_100_apartments | open_c_all_ages | nycha |
|---|---|---|---|---|---|---|---|
| 808,705 | Brooklyn | 765 LINCOLN AVENUE | 294 | 381 | 129.60 | 435 |  |
| 100,292 | Bronx | 2265 OLINVILLE AVENUE | 40 | 378 | 945.00 | 380 |  |
| 297,443 | Brooklyn | 1449 FULTON STREET | 16 | 303 | 1,893.80 | 310 |  |
| 65,175 | Bronx | 530 EAST 169 STREET | 321 | 302 | 94.10 | 332 |  |
| 296,978 | Brooklyn | 8501 FT HAMILTON PARKWAY | 51 | 297 | 582.40 | 320 |  |
| 934,917 | Bronx | 331 EAST 132 STREET | 221 | 261 | 118.10 | 262 |  |
| 314,175 | Brooklyn | 553 HOWARD AVENUE | 12 | 251 | 2,091.70 | 261 |  |
| 72,216 | Bronx | 655 EAST 234 STREET | 55 | 241 | 438.20 | 257 |  |
| 119,843 | Bronx | 2179 WASHINGTON AVENUE | 34 | 238 | 700.00 | 297 |  |
| 346,402 | Brooklyn | 2026 NOSTRAND AVENUE | 11 | 237 | 2,154.50 | 243 |  |
| 36,763 | Manhattan | 33 WEST 89 STREET | 9 | 235 | 2,611.10 | 236 |  |
| 49,694 | Bronx | 3475 BIVONA STREET | 148 | 234 | 158.10 | 234 |  |
| 326,066 | Brooklyn | 675 LINCOLN AVENUE | 319 | 229 | 71.80 | 271 |  |
| 60,430 | Bronx | 1726 DAVIDSON AVENUE | 74 | 222 | 300.00 | 234 |  |
| 327,587 | Brooklyn | 912 LINDEN BOULEVARD | 16 | 222 | 1,387.50 | 227 |  |

**Fifteen highest rates among buildings with 20+ apartments**

A list for checking the data, not a ranking of buildings.

| buildingid | borough | address | apartments | open_c_last_5y | per_100_apartments | open_c_all_ages | nycha |
|---|---|---|---|---|---|---|---|
| 100,292 | Bronx | 2265 OLINVILLE AVENUE | 40 | 378 | 945.00 | 380 |  |
| 119,863 | Bronx | 2268 WASHINGTON AVENUE | 20 | 181 | 905.00 | 183 |  |
| 313,097 | Brooklyn | 509 HINSDALE STREET | 21 | 169 | 804.80 | 172 |  |
| 294,879 | Brooklyn | 2325 FOSTER AVENUE | 27 | 205 | 759.30 | 211 |  |
| 487,428 | Queens | 33-54 83 STREET | 29 | 219 | 755.20 | 220 |  |
| 119,843 | Bronx | 2179 WASHINGTON AVENUE | 34 | 238 | 700.00 | 297 |  |
| 117,077 | Bronx | 2381 VALENTINE AVENUE | 28 | 186 | 664.30 | 191 |  |
| 140,626 | Brooklyn | 270 15 STREET | 20 | 129 | 645.00 | 138 |  |
| 43,379 | Manhattan | 609 WEST 180 STREET | 21 | 130 | 619.00 | 212 |  |
| 67,520 | Bronx | 374 EAST 209 STREET | 27 | 164 | 607.40 | 181 |  |
| 347,747 | Brooklyn | 540 OCEAN AVENUE | 20 | 121 | 605.00 | 126 |  |
| 296,978 | Brooklyn | 8501 FT HAMILTON PARKWAY | 51 | 297 | 582.40 | 320 |  |
| 81,592 | Bronx | 2497 GRAND AVENUE | 37 | 212 | 573.00 | 224 |  |
| 259,063 | Brooklyn | 1155 EAST 35 STREET | 38 | 215 | 565.80 | 221 |  |
| 990,671 | Queens | 142-11 CHERRY AVENUE | 20 | 109 | 545.00 | 109 |  |

_Section runtime: 1.8 s._

## 11. Geography

Decides whether neighborhoods (2020 NTAs) or community districts are the defensible unit for rates.

- Of 238,746 buildings with records, 3 carry more than one neighborhood name, 4 more than one tract and 1 more than one community district; 104 have no neighborhood on any record.

**Violation records missing each geographic field (percent)**

| borough | records | latitude_missing_pct | nta_missing_pct | censustract_missing_pct | communityboard_missing_pct | councildistrict_missing_pct | bin_missing_pct | bbl_missing_pct | coordinates_outside_city |
|---|---|---|---|---|---|---|---|---|---|
| Manhattan | 2,178,570 | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 | 0.06 | 0.06 | 0 |
| Bronx | 3,396,106 | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 | 0.07 | 0.07 | 0 |
| Brooklyn | 4,325,537 | 0.02 | 0.02 | 0.02 | 0.02 | 0.02 | 0.10 | 0.10 | 0 |
| Queens | 1,395,215 | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 | 0.14 | 0.14 | 0 |
| Staten Island | 193,624 | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 | 0.16 | 0.16 | 0 |

**Neighborhood names on violation records against the 2020 NTA list**

The reference lists 262 neighborhoods. The file's documentation describes codes such as 'BX31'; the field actually holds names.

| result | distinct_names | records | records_pct |
|---|---|---|---|
| exact 2020 name | 202 | 11,470,787 | 99.86 |
| cut at 50 characters, one possible 2020 name | 2 | 16,000 | 0.14 |
| no 2020 match | 0 | 0 | 0.00 |

**Neighborhood names with no 2020 match**

| name | records |
|---|---|

**Census tracts on violation records, checked against their own neighborhood**

High agreement in rows 1 and 2 means the tracts are 2020 tracts and can be read reliably.

| result | distinct_tract_and_name_pairs | records | records_pct |
|---|---|---|---|
| 1: zero-padded reading is a 2020 tract in the recorded neighborhood | 625 | 2,787,137 | 24.26 |
| 2: reading with implied '00' is a 2020 tract in the recorded neighborhood | 1,611 | 8,699,634 | 75.74 |
| 4: not a 2020 tract under either reading | 2 | 16 | 0.00 |

**Eligible buildings: neighborhood from the building file's own tract**

Eligible = active buildings with 3+ apartments. This route covers buildings with no violation record.

| result | buildings | buildings_pct | apartments | apartments_pct |
|---|---|---|---|---|
| 1: exactly one 2020 neighborhood | 156,877 | 98.53 | 2,639,644 | 97.25 |
| 2: two readings, two neighborhoods | 1,592 | 1.00 | 27,058 | 1.00 |
| 3: not a 2020 tract under either reading | 751 | 0.47 | 47,237 | 1.74 |
| 4: tract missing | 2 | 0.00 | 304 | 0.01 |

**Eligible buildings with records: does the building-file tract agree?**

Tests the undocumented tract vintage in the building file against an independent source.

| result | buildings | buildings_pct | apartments | apartments_pct |
|---|---|---|---|---|
| building-file tract agrees with neighborhood on its violation records | 147,563 | 99.57 | 2,483,389 | 98.44 |
| building-file tract points to a different neighborhood | 18 | 0.01 | 426 | 0.02 |
| building-file tract unusable | 626 | 0.42 | 38,994 | 1.55 |

**Eligible buildings: best available neighborhood assignment**

| result | buildings | buildings_pct | apartments | apartments_pct |
|---|---|---|---|---|
| 1: neighborhood from its own violation records | 148,207 | 93.08 | 2,522,809 | 92.95 |
| 2: neighborhood from building-file tract only | 10,772 | 6.77 | 181,580 | 6.69 |
| 3: cannot be placed in a neighborhood | 243 | 0.15 | 9,854 | 0.36 |

**Eligible buildings: community district from the building file**

| result | buildings | buildings_pct | apartments | apartments_pct |
|---|---|---|---|---|
| 1: valid district, agrees with violation records | 147,991 | 92.95 | 2,512,618 | 92.57 |
| 2: valid district, no violation record to compare | 11,015 | 6.92 | 191,434 | 7.05 |
| 3: community district missing or not a real district | 23 | 0.01 | 1,958 | 0.07 |
| 4: valid district, disagrees with violation records | 193 | 0.12 | 8,233 | 0.30 |

_Section runtime: 37.4 s._

## 12. Policy regime

Heat and hot-water violations in October and November of each year, 2019 to 2026.


**Order numbers whose descriptions cite the heat or hot-water sections**

Used = at least 500 records and at least 80% of the order's records cite 27-2029 or 27-2031.

| order | records_citing_section | records_with_order | pct | used | example_description |
|---|---|---|---|---|---|
| 670 | 126,059 | 129,295 | 97.50 | yes | § 27-2031 ADM CODE PROVIDE HOT WATER AT ALL HOT WATER FIXTURES IN THE ENTIRE APARTMENT LOCATED AT APT 2, 2nd STORY, 1st  |
| 666 | 56,111 | 56,111 | 100.00 | yes | § 27-2029 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF HEAT FOR THE APARTMENT IN THE ENTIRE APARTMENT LOCATED AT APT 4D, 4th S |
| 970 | 28,927 | 28,927 | 100.00 | yes | § 27-2031 ADMIN. CODE: PROVIDE HOT WATER AT ALL HOT WATER FIXTURES IN THE ENTIRE APARTMENT LOCATED AT APT 1, 1st STORY,  |
| 966 | 13,213 | 13,213 | 100.00 | yes | § 27-2029 ADMIN. CODE: PROVIDE AN ADEQUATE SUPPLY OF HEAT FOR THE APARTMENT IN THE ENTIRE APARTMENT LOCATED AT APT 1, 1s |
| 674 | 891 | 1,021 | 87.30 | yes | § 27-2029 ADM CODE DEVICE PRESENT ON CENTRAL HEATING SYSTEM WHICH IS CAPABLE OF CAUSING AN OTHERWISE OPERABLE SYSTEM TO  |
| 969 | 22 | 22 | 100.00 |  | SECTION 27-2031 ADMIN. CODE: INSTALL CENTRAL HOT WATER SYSTEM OR, IF FEASIBLE, INDIVIDUAL HOT WATER HEATERS, AND FILE AN |
| 669 | 19 | 36 | 52.80 |  | SECTION 27-2031 ADM CODE INSTALL CENTRAL HOT WATER SYSTEM OR, IF FEASIBLE, INDIVIDUAL HOT WATER HEATERS, AND FILE AN APP |
| 1061 | 2 | 11,522 | 0.00 |  | SECTION 27-2087 ADM CODE - DISCONTINUE USE OF ROOMS FOR LIVING, DISCONNECT PLUMBING FIXTURES WHERE ILLEGAL AND PROPERLY  |
| 1041 | 1 | 9,929 | 0.00 |  | SECTION 27-2073 ADM CODE - DISCONTINUE UNLAWFUL COOKING SPACE OR FILE PLANS AND APPLICATION WITH THIS DEPARTMENT TO LEGA |

**Heat and hot-water violations, October and November**

A building-date is one building on one inspection date. November 2026 is cut short by the snapshot and by approval lag, so compare October with October.

| month | building_dates | buildings | records | records_per_building_date | building_dates_with_2plus_apartments | pct | mean_apartments_per_building_date | max_apartments | building_dates_without_apartment |
|---|---|---|---|---|---|---|---|---|---|
| 2019-10 | 609 | 491 | 656 | 1.08 | 35 | 5.70 | 1.06 | 3 | 2 |
| 2019-11 | 1,309 | 1,088 | 1,610 | 1.23 | 52 | 4.00 | 1.04 | 3 | 1 |
| 2020-10 | 512 | 422 | 575 | 1.12 | 31 | 6.10 | 1.05 | 3 | 5 |
| 2020-11 | 847 | 680 | 1,027 | 1.21 | 70 | 8.30 | 1.09 | 3 | 2 |
| 2021-10 | 601 | 471 | 637 | 1.06 | 27 | 4.50 | 1.05 | 4 | 5 |
| 2021-11 | 1,243 | 1,008 | 1,490 | 1.20 | 33 | 2.70 | 1.02 | 4 | 6 |
| 2022-10 | 999 | 846 | 1,129 | 1.13 | 54 | 5.40 | 1.06 | 4 | 5 |
| 2022-11 | 1,425 | 1,169 | 1,782 | 1.25 | 50 | 3.50 | 1.05 | 12 | 1 |
| 2023-10 | 1,411 | 1,106 | 1,565 | 1.11 | 94 | 6.70 | 1.07 | 8 | 8 |
| 2023-11 | 2,798 | 2,212 | 3,536 | 1.26 | 121 | 4.30 | 1.05 | 4 | 3 |
| 2024-10 | 1,123 | 904 | 1,293 | 1.15 | 142 | 12.60 | 1.13 | 5 | 2 |
| 2024-11 | 1,877 | 1,510 | 2,332 | 1.24 | 200 | 10.70 | 1.11 | 5 | 5 |
| 2025-10 | 1,534 | 1,143 | 1,861 | 1.21 | 247 | 16.10 | 1.16 | 5 | 11 |
| 2025-11 | 2,742 | 2,033 | 3,803 | 1.39 | 426 | 15.50 | 1.17 | 11 | 5 |
| 2026-10 | 1,814 | 1,252 | 2,588 | 1.43 | 502 | 27.70 | 1.37 | 13 | 5 |
| 2026-11 | 2,222 | 1,687 | 3,510 | 1.58 | 651 | 29.30 | 1.40 | 18 | 3 |

_Section runtime: 29.3 s._
