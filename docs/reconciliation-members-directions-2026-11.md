# Reconciliation: members and directions on api.eduskunta.fi (2026-11-26)

`load members` and `load directions` moved from avoindata (`MemberOfParliament`, `VaskiData`)
to api.eduskunta.fi. Both new loaders were run into a scratch database and compared with the
rows stored from avoindata on 2026-10-08 (members) and 2026-10-08…2026-11-26 (directions).
This file lists every difference; the README has the summary. "old" is the stored avoindata
value, "new" the api.eduskunta.fi value. `source_url` and `loaded_at` differ on every row by
design and are not listed.

## members

2677 MPs in both, same `person_id`s (only old: 0, only new: 0).

| column | rows differing |
|---|---|
| `person_id` | 0 |
| `last_name` | 0 |
| `first_name` | 7 |
| `full_first_names` | 0 |
| `sort_name` | 0 |
| `person_type` | 0 |
| `birth_year` | 0 |
| `birth_place` | 0 |
| `death_date` | 3 |
| `gender` | 0 |
| `home_municipality` | 0 |
| `profession` | 240 |
| `mp_ended_date` | 1 |
| `party` | 0 |
| `minister` | 7 |
| `current_group_code` | 0 |
| `current_group_name` | 0 |
| `current_district_code` | 0 |
| `current_district_name` | 0 |

### `members.first_name` (7)

| person_id | old | new |
|---|---|---|
| 910519 | Anni | Anni Maria |
| 910550 | Erkki | Erkki Pekka |
| 910765 | Tellervo Maria | Tellervo |
| 911013 | Eemil | Emil |
| 911436 | Jussi | Walter Jussi |
| 911547 | K. J. | K.J. |
| 911704 | Kaarlo | Kaarlo K.J. |

### `members.death_date` (3)

| person_id | old | new |
|---|---|---|
| 112 | NULL | 2026 |
| 258 | NULL | 2023 |
| 910091 | NULL | 2022 |

### `members.profession` (240)

| person_id | old | new |
|---|---|---|
| 108 | pastori, metsänhoitaja, työkeskuksen johtaja, rovasti | pastori, metsänhoitaja |
| 113 | ylilääkäri, sisätauti- ja keuhkosairauksien erikoislääkäri, lääkintöneuvos | ylilääkäri, sisätauti- ja keuhkosairauksien erikoislääkäri |
| 117 | pastori, aluetoimittaja, rovasti | pastori, aluetoimittaja |
| 142 | teologian tohtori, professori, yliopiston rehtori | teologian tohtori, professori |
| 176 | lakitieteen lisensiaatti, varatuomari, valtiotieteen maisteri | lakitieteen lisensiaatti, varatuomari |
| 188 | maanviljelijä, agrologi, johtaja, valtiopäiväneuvos | maanviljelijä, agrologi |
| 193 | kauppatieteiden lisensiaatti, filosofian maisteri, johtaja | kauppatieteiden lisensiaatti, filosofian maisteri |
| 196 | dosentti, filosofian tohtori, maaherra | dosentti, filosofian tohtori |
| 220 | kasvatustieteiden tohtori, dosentti, opetusneuvos | kasvatustieteiden tohtori, dosentti |
| 259 | ministeri, kauppatieteiden maisteri, suurlähettiläs | ministeri, kauppatieteiden maisteri |
| 263 | ekonomi, kaupunginjohtaja, ylipormestari | ekonomi, kaupunginjohtaja |
| 270 | maanviljelijä, agrologi, valtiopäiväneuvos | maanviljelijä, agrologi |
| 281 | lehtori, rovasti, kunnallisneuvos | lehtori, rovasti |
| 303 | valtiotieteen maisteri, Suomen Pankin johtokunnan jäsen, valtioneuvos | valtiotieteen maisteri, Suomen Pankin johtokunnan jäsen |
| 342 | varatuomari, pankinjohtaja, ministeri | varatuomari, pankinjohtaja |
| 374 | hallintotieteiden maisteri, tilintarkastaja, JHTT, HTM | hallintotieteiden maisteri, tilintarkastaja |
| 383 | sairaanhoidon opettaja, terveydenhoitaja, sairaanhoitaja | sairaanhoidon opettaja, terveydenhoitaja |
| 479 | varatuomari, työvoimapiirin lakimies | varatuomari |
| 554 | toimitusjohtaja, valtiotieteen lisensiaatti | toimitusjohtaja |
| 955 | kasvatustieteen maisteri, erityisluokanopettaja, yo-merkonomi | kasvatustieteen maisteri, erityisluokanopettaja |
| 1307 | hankejohtaja, syöpätautien erikoislääkäri | hankejohtaja |
| 1378 | valtiotieteen tohtori, yrittäjä | valtiotieteen tohtori |
| 1479 | yhteisötyöntekijä, turvallisuusvalvoja | yhteisötyöntekijä |
| 1521 | järjestämistoimitsija | koneasentaja, järjestämistoimitsija |
| 910013 | LVI-teknikko, peruskoulunopettaja, kaupunkineuvos | LVI-teknikko, peruskoulunopettaja |
| 910023 | pankinjohtaja, kunnallisneuvos, maanviljelijä | pankinjohtaja, kunnallisneuvos |
| 910033 | agrologi, kunnanjohtaja, kunnallisneuvos | agrologi, kunnanjohtaja |
| 910037 | varatuomari, asianajaja, maakuntaneuvos | varatuomari, asianajaja |
| 910039 | varatuomari, hovioikeudenneuvos, everstiluutnantti evp | varatuomari, hovioikeudenneuvos |
| 910046 | filosofian maisteri, teologian maisteri, kappalainen, rovasti | filosofian maisteri, teologian maisteri |
| 910047 | teologian tohtori, filosofian tohtori, arkkipiispa | teologian tohtori, filosofian tohtori |
| 910052 | puutarhaopettaja, emäntä, opetusneuvos | puutarhaopettaja, emäntä |
| 910061 | lääketieteen lisensiaatti, johtava ylilääkäri ja oikeuspsykiatri, lääkintöneuvos | lääketieteen lisensiaatti, johtava ylilääkäri ja oikeuspsykiatri |
| 910070 | valtiotieteen maisteri, kauppatieteiden lisensiaatti, kouluneuvos | valtiotieteen maisteri, kauppatieteiden lisensiaatti |
| 910071 | maanviljelijä, toimitusjohtaja, teollisuusneuvos | maanviljelijä, toimitusjohtaja |
| 910079 | lääketieteen lisensiaatti, toimitusjohtaja, asessori | lääketieteen lisensiaatti, toimitusjohtaja |
| 910096 | agrologi, maaherra, valtioneuvos | agrologi, maaherra |
| 910105 | pienviljelijä, työmies, piirisihteeri | pienviljelijä, työmies |
| 910106 | agronomi, maatalousoppilaitoksen johtaja, maanviljelysneuvos | agronomi, maatalousoppilaitoksen johtaja |
| 910110 | valtiotieteen maisteri, kaupunginjohtaja, kaupunkineuvos | valtiotieteen maisteri, kaupunginjohtaja |
| 910111 | maanviljelijä, pankinjohtaja, kunnallisneuvos | maanviljelijä, pankinjohtaja |
| 910115 | opistonrehtori, rovasti, sosiaalineuvos | opistonrehtori, rovasti |
| 910116 | maanviljelijä, kunnallisneuvos, maanviljelysneuvos | maanviljelijä, kunnallisneuvos |
| 910120 | valtiotieteen kandidaatti, kouluttaja, psykoterapeutti | valtiotieteen kandidaatti, kouluttaja |
| 910122 | valtiotieteen kandidaatti, puoluesihteeri, maaherra | valtiotieteen kandidaatti, puoluesihteeri |
| 910132 | varatuomari, kihlakunnanneuvos, poliisineuvos | varatuomari, kihlakunnanneuvos |
| 910136 | apulaisjohtaja, herastuomari, sosiaalineuvos | apulaisjohtaja, herastuomari |
| 910142 | kansakoulunopettaja, kaupunginjohtaja, kaupunkineuvos | kansakoulunopettaja, kaupunginjohtaja |
| 910145 | maanviljelijä, kunnallisneuvos, maanviljelysneuvos | maanviljelijä, kunnallisneuvos |
| 910147 | sosionomi, kunnanjohtaja, kunnallisneuvos | sosionomi, kunnanjohtaja |
| 910149 | agronomi, maanviljelijä, maanviljelysneuvos | agronomi, maanviljelijä |
| 910151 | maatalous- ja metsätieteiden kandidaatti, maanviljelijä, maanviljelysneuvos | maatalous- ja metsätieteiden kandidaatti, maanviljelijä |
| 910161 | agronomi, maanviljelijä, maanviljelysneuvos | agronomi, maanviljelijä |
| 910171 | majuri, radio- ja televisiotoimittaja, kamarineuvos | majuri, radio- ja televisiotoimittaja |
| 910173 | pastori, osastopäällikkö, sosiaalineuvos | pastori, osastopäällikkö |
| 910177 | filosofian maisteri, sosiaalijohtaja, sosiaalineuvos | filosofian maisteri, sosiaalijohtaja |
| 910184 | yhteiskuntatieteiden maisteri, maaherra | yhteiskuntatieteiden maisteri |
| 910193 | agrologi, maatalousneuvoja, hallintojohtaja, ministeri | agrologi, maatalousneuvoja |
| 910194 | terveyssisar-kätilö, sairaanhoitajajohtaja, sosiaalineuvos | terveyssisar-kätilö, sairaanhoitajajohtaja |
| 910195 | merkonomi, vakuutuspäällikkö, sosiaalineuvos | merkonomi, vakuutuspäällikkö |
| 910198 | agrologi, maatalousneuvoja, kunnallisneuvos | agrologi, maatalousneuvoja |
| 910201 | varatuomari, asianajaja, pormestari | varatuomari, asianajaja |
| 910206 | pankinjohtaja, maanviljelijä, talousneuvos | pankinjohtaja, maanviljelijä |
| 910208 | sosionomi, kirjanpitäjä, kunnallisneuvos | sosionomi, kirjanpitäjä |
| 910237 | filosofian lisensiaatti, osastonjohtaja, senaattori | filosofian lisensiaatti, osastonjohtaja |
| 910238 | maanviljelijä, liikemies, maallikkosaarnaaja | maanviljelijä, liikemies |
| 910243 | maaherra, ministeri, valtiotieteen tohtori h.c. | maaherra, ministeri |
| 910246 | filosofian maisteri, rehtori, rovasti, kouluneuvos | filosofian maisteri, rehtori |
| 910247 | maanviljelijä, pankinjohtaja, kirjakauppias | maanviljelijä, pankinjohtaja |
| 910305 | varatuomari, tilanomistaja, vapaaherra | varatuomari, tilanomistaja |
| 910325 | agronomi, kartanonomistaja, majuri evp. | agronomi, kartanonomistaja |
| 910333 | lakitieteen tohtori, senaattori, kunnallispormestari | lakitieteen tohtori, senaattori |
| 910334 | filosofian maisteri, toimittaja, miekkailunopettaja | filosofian maisteri, toimittaja |
| 910346 | molempien oikeuksien kandidaatti, toimitusjohtaja, ministeri | molempien oikeuksien kandidaatti, toimitusjohtaja |
| 910355 | pääjohtaja, valtioneuvos, valtiotieteen tohtori h.c. | pääjohtaja, valtioneuvos |
| 910362 | agronomi, tilanomistaja, pankinjohtaja | agronomi, tilanomistaja |
| 910367 | lakitieteen tohtori, senaattori, pääjohtaja | lakitieteen tohtori, senaattori |
| 910369 | pienviljelijä, kirvesmies, kunnallisneuvos | pienviljelijä, kirvesmies |
| 910370 | kansakoulunopettaja, toiminnanjohtaja, kunnallisneuvos | kansakoulunopettaja, toiminnanjohtaja |
| 910383 | kirkkoherra, lääninrovasti, teologian tohtori h.c. | kirkkoherra, lääninrovasti |
| 910395 | maanviljelijä, säästöpankinjohtaja, kunnallisneuvos | maanviljelijä, säästöpankinjohtaja |
| 910399 | pastori, filosofian maisteri, päätoimittaja | pastori, filosofian maisteri |
| 910406 | valtioneuvos, johtaja, filosofian tohtori h.c. | valtioneuvos, johtaja |
| 910408 | filosofian maisteri, vakuutusylitarkastaja, kanslianeuvos | filosofian maisteri, vakuutusylitarkastaja |
| 910415 | director cantus, pankinjohtaja, kunnallisneuvos | director cantus, pankinjohtaja |
| 910422 | filosofian maisteri, päätoimittaja, maaherra | filosofian maisteri, päätoimittaja |
| 910440 | maanviljelijä, herastuomari, kunnallisneuvos | maanviljelijä, herastuomari |
| 910441 | maanviljelijä, agrologi, kunnallisneuvos | maanviljelijä, agrologi |
| 910444 | maanviljelijä, maaherra, ministeri | maanviljelijä, maaherra |
| 910447 | maatalousneuvoja, torppari, säästöpankin kamreeri | maatalousneuvoja, torppari |
| 910468 | varatuomari, pankinjohtaja, valtiotieteen tohtori h.c. | varatuomari, pankinjohtaja |
| 910485 | agronomi, osastopäällikkö, maanviljelysneuvos | agronomi, osastopäällikkö |
| 910486 | agronomi, koulunjohtaja, maanviljelysneuvos | agronomi, koulunjohtaja |
| 910487 | agronomi, pankinjohtaja, maanviljelijä | agronomi, pankinjohtaja |
| 910490 | filosofian tohtori, ylijohtaja, senaattori | filosofian tohtori, ylijohtaja |
| 910503 | filosofian tohtori, senaattori, ministeri | filosofian tohtori, senaattori |
| 910508 | agronomi, maanviljelijä, maanviljelysneuvos | agronomi, maanviljelijä |
| 910522 | peltiseppä, toimitusjohtaja, talonomistaja | peltiseppä, toimitusjohtaja |
| 910525 | kanttori-urkuri, director cantus, maanviljelijä | kanttori-urkuri, director cantus |
| 910546 | filosofian maisteri, sokeainkoulun johtaja, sosiaalineuvos | filosofian maisteri, sokeainkoulun johtaja |
| 910550 | kansakoulunopettaja, koulunjohtaja, opetusneuvos | kansakoulunopettaja, koulunjohtaja |
| 910561 | agrologi, piirikonsulentti, pienviljelijä | agrologi, piirikonsulentti |
| 910562 | maanviljelijä, maatalouskerhoteknikko, toimitusjohtaja | maanviljelijä, maatalouskerhoteknikko |
| 910567 | kihlakunnantuomari, laamanni, lääketiteen ja kirurgian tohtori h. c. | kihlakunnantuomari, laamanni |
| 910572 | filosofian maisteri, päätoimittaja, kirjailija ("Vaasan Jaakkoo") | filosofian maisteri, päätoimittaja |
| 910582 | filosofian kandidaatti, työväenopiston johtaja, kouluneuvos | filosofian kandidaatti, työväenopiston johtaja |
| 910613 | kansakoulunopettaja, sanomalehdentoimittaja, pankinjohtaja | kansakoulunopettaja, sanomalehdentoimittaja |
| 910614 | maanviljelijä, liikemies, kunnallisneuvos | maanviljelijä, liikemies |
| 910624 | agrologi, maanviljelijä, kunnallisneuvos | agrologi, maanviljelijä |
| 910632 | agronomi, toiminnanjohtaja, maanviljelysneuvos | agronomi, toiminnanjohtaja |
| 910639 | filosofian maisteri, kansakoulunopettaja, kansakoulujen tarkastaja | filosofian maisteri, kansakoulunopettaja |
| 910650 | agronomi, asutustarkastaja, maanviljelijä | agronomi, asutustarkastaja |
| 910656 | ekonomi, lainopin kandidaatti, kaupunginjohtaja | ekonomi, lainopin kandidaatti |
| 910658 | vääpeli evp., maanviljelijä, kunnallisneuvos | vääpeli evp., maanviljelijä |
| 910667 | opettajakandidaatti, päätoimittaja, opettaja | opettajakandidaatti, päätoimittaja |
| 910689 | filosofian maisteri, rehtori, kaupunginjohtaja | filosofian maisteri, rehtori |
| 910694 | agronomi, maanviljelijä, maanviljelysneuvos | agronomi, maanviljelijä |
| 910696 | metsätyömies, piirisihteeri, kunnallisneuvos | metsätyömies, piirisihteeri |
| 910708 | lakitieteen tohtori, tasavallan presidentti | lakitieteen tohtori, Tasavallan Presidentti |
| 910715 | agrologi, toiminnanjohtaja, kotiseutuneuvos | agrologi, toiminnanjohtaja |
| 910739 | maanviljelijä, kansakoulunopettaja, maallikkosaarnaaja | maanviljelijä, kansakoulunopettaja |
| 910753 | agronomi, maamieskoulun johtaja, maanviljelysneuvos | agronomi, maamieskoulun johtaja |
| 910771 | kansakoulunopettaja, maanviljelijä, kunnallisneuvos | kansakoulunopettaja, maanviljelijä |
| 910780 | agronomi, toimitusjohtaja, maanviljelysneuvos | agronomi, toimitusjohtaja |
| 910792 | filosofian tohtori, professori, toimitusjohtaja | filosofian tohtori, professori |
| 910793 | maatalous-ja metsätieteiden maisteri, piiripäällikkö | maatalous-ja metsätieteiden maisteri |
| 910794 | agronomi, maanviljelijä, maanviljelysneuvos | agronomi, maanviljelijä |
| 910796 | agronomi, pankinjohtaja, kunnallisneuvos | agronomi, pankinjohtaja |
| 910810 | varatuomari, laamanni, eduskunnan sihteeri | varatuomari, laamanni |
| 910824 | kansakoulunopettaja, talousjohtaja, toimittaja | kansakoulunopettaja, talousjohtaja |
| 910832 | agronomi, maanviljelijä, kauppias | agronomi, maanviljelijä |
| 910838 | kirkkoherra, teologian tohtori, rovasti | kirkkoherra, teologian tohtori |
| 910840 | valtiotieteen tohtori, pääjohtaja, ministeri | valtiotieteen tohtori, pääjohtaja |
| 910842 | filosofian kandidaatti, sanomalehdentoimittaja | filosofian kandidaatti |
| 910850 | agronomi, pääjohtaja, maanviljelijä | agronomi, pääjohtaja |
| 910863 | varatuomari, filosofian maisteri, vuorineuvos | varatuomari, filosofian maisteri |
| 910865 | maanviljelijä, maaherra, maanviljelysneuvos | maanviljelijä, maaherra |
| 910877 | filosofian maisteri, rehtori, kunnallisneuvos | filosofian maisteri, rehtori |
| 910878 | agrologi, maanviljelijä, talousneuvos | agrologi, maanviljelijä |
| 910893 | diplomiarkkitehti, pääjohtaja, professori | diplomiarkkitehti, pääjohtaja |
| 910899 | kansakoulunopettaja, pankinjohtaja, kunnallisneuvos | kansakoulunopettaja, pankinjohtaja |
| 910904 | maanviljelijä, säästöpankinjohtaja, kunnallisneuvos | maanviljelijä, säästöpankinjohtaja |
| 910905 | varatuomari, maanviljelijä, säästöpankinjohtaja | varatuomari, maanviljelijä |
| 910926 | lakitieteen lisensiaatti, pankinjohtaja, ministeri | lakitieteen lisensiaatti, pankinjohtaja |
| 910937 | kirjailija, päätoimittaja, professori | kirjailija, päätoimittaja |
| 910952 | kansakoulunopettaja, maanviljelijä, kunnallisneuvos | kansakoulunopettaja, maanviljelijä |
| 910961 | filosofian maisteri, osastopäällikkö, kanslianeuvos | filosofian maisteri, osastopäällikkö |
| 910986 | agronomi, filosofian maisteri, maamieskoulun johtaja | agronomi, filosofian maisteri |
| 910987 | merkonomi, hedelmäviljelijä, kunnallisneuvos | merkonomi, hedelmäviljelijä |
| 910989 | maanviljelijä, toiminnanjohtaja, kunnallisneuvos | maanviljelijä, toiminnanjohtaja |
| 910996 | agrologi, viljelypäällikkö, maanviljelysneuvos | agrologi, viljelypäällikkö |
| 910999 | professori, senaattori, kansleri | professori, senaattori |
| 911013 | maanviljelijä, kunnallisneuvos, ministeri | maanviljelijä, kunnallisneuvos |
| 911063 | filosofian maisteri, varatuomari, asiamies | filosofian maisteri, varatuomari |
| 911067 | agronomi, tilanomistaja,, kunnallisneuvos | agronomi, tilanomistaja, |
| 911079 | lainopin kandidaatti, pastori, asianajaja | lainopin kandidaatti, pastori |
| 911111 | filosofian tohtori, toimitusjohtaja,, vuorineuvos | filosofian tohtori, toimitusjohtaja, |
| 911130 | agronomi, maanviljelijä, maanviljelysneuvos | agronomi, maanviljelijä |
| 911141 | agronomi, toiminnanjohtaja, maanviljelysneuvos | agronomi, toiminnanjohtaja |
| 911142 | filosofian maisteri, maanviljelijä, maanviljelysneuvos | filosofian maisteri, maanviljelijä |
| 911144 | maanviljelijä, säästöpankinjohtaja, kunnallisneuvos | maanviljelijä, säästöpankinjohtaja |
| 911148 | piirilääkäri, professori, kirjailija | piirilääkäri, professori |
| 911153 | filosofian kandidaatti, rehtori, opetusneuvos | filosofian kandidaatti, rehtori |
| 911167 | agronomi, toimitusjohtaja, maanviljelysneuvos | agronomi, toimitusjohtaja |
| 911176 | maanviljelijä, toimitusjohtaja, kunnallisneuvos | maanviljelijä, toimitusjohtaja |
| 911186 | lakitieteen tohtori, valtioneuvos, Tasavallan Presidentti | lakitieteen tohtori, valtioneuvos |
| 911191 | maanviljelijä, maallikkosaarnaaja, kunnallisneuvos | maanviljelijä, maallikkosaarnaaja |
| 911196 | filosofian maisteri, kansanopiston johtaja, kouluneuvos | filosofian maisteri, kansanopiston johtaja |
| 911203 | vapaaherra, professori, valtioneuvos | vapaaherra, professori |
| 911205 | tilanomistaja, senaattori, maanviljelysneuvos | tilanomistaja, senaattori |
| 911215 | agronomi, maaherra, valtioneuvos | agronomi, maaherra |
| 911217 | filosofian kandidaatti, lakitieteen kandidaatti, asianajaja | filosofian kandidaatti, lakitieteen kandidaatti |
| 911218 | filosofian kandidaatti, metsänhoitaja, pääjohtaja | filosofian kandidaatti, metsänhoitaja |
| 911221 | filosofian maisteri, oikeusneuvos, tilanomistaja | filosofian maisteri, oikeusneuvos |
| 911228 | maanviljelijä, everstiluutnantti evp, poliisineuvos | maanviljelijä, everstiluutnantti evp |
| 911238 | filosofian kandidaatti, kansanopiston johtaja, konsuli | filosofian kandidaatti, kansanopiston johtaja |
| 911241 | maanviljelijä, kunnallisneuvos, herastuomari | maanviljelijä, kunnallisneuvos |
| 911242 | filosofian maisteri, kansakoulujen tarkastaja, kouluneuvos | filosofian maisteri, kansakoulujen tarkastaja |
| 911257 | toimittaja, liikemies, talousneuvos | toimittaja, liikemies |
| 911261 | maanviljelijä, pankinjohtaja, kunnallisneuvos | maanviljelijä, pankinjohtaja |
| 911268 | filosofian maisteri, teologian kandidaatti, yliopettaja | filosofian maisteri, teologian kandidaatti |
| 911292 | varatuomari, yliasiamies, vuorineuvos | varatuomari, yliasiamies |
| 911299 | agronomi, koulunjohtaja, maanviljelijä | agronomi, koulunjohtaja |
| 911340 | filosofian maisteri, toimittaja, pääkonsuli | filosofian maisteri, toimittaja |
| 911345 | lakitieteen tohtori, senaattori, korkeimman hallinto-oikeuden presidentti | lakitieteen tohtori, senaattori |
| 911346 | kansakoulunopettaja, toiminnanjohtaja, kouluneuvos | kansakoulunopettaja, toiminnanjohtaja |
| 911347 | lääketiteen lisensiaatti, pääjohtaja, professori | lääketiteen lisensiaatti, pääjohtaja |
| 911349 | filosofian tohtori, Tasavallan Presidentti | filosofian tohtori |
| 911353 | lakitieteen tohtori, senaattori, toimitusjohtaja | lakitieteen tohtori, senaattori |
| 911354 | maanviljelijä, pankinjohtaja, taloustirehtööri | maanviljelijä, pankinjohtaja |
| 911363 | filosofian maisteri, rehtori, kouluneuvos | filosofian maisteri, rehtori |
| 911383 | varatuomari, pankinjohtaja, maaherra | varatuomari, pankinjohtaja |
| 911392 | filosofian maisteri, lehtori, opetusneuvos | filosofian maisteri, lehtori |
| 911394 | lakitieteen lisensiaatti, kaupunginjohtaja, ylipormestari | lakitieteen lisensiaatti, kaupunginjohtaja |
| 911396 | lakitieteen kandidaatti, valtiotieteen tohtori h.c., Tasavallan Presidentti | lakitieteen kandidaatti, valtiotieteen tohtori h.c. |
| 911403 | agrologi, maanviljelijä, kunnallisneuvos | agrologi, maanviljelijä |
| 911412 | agronomi, maanviljelijä, opetusneuvos, lääketieteenja kirurgian tohtori h.c. | agronomi, maanviljelijä |
| 911448 | varatuomari, rovasti, hallitusneuvos | varatuomari, rovasti |
| 911450 | teologian kandidaatti, kansanopiston rehtori, rovasti | teologian kandidaatti, kansanopiston rehtori |
| 911457 | yhteiskuntatieteen maisteri, kunnallisopiston johtaja | yhteiskuntatieteen maisteri |
| 911470 | diplomi-insinööri, vuorineuvos, tekniikan tohtori h.c. | diplomi-insinööri, vuorineuvos |
| 911471 | filosofian maisteri, rehtori, kouluneuvos | filosofian maisteri, rehtori |
| 911473 | maanviljelijä, agrologi, kunnallisneuvos | maanviljelijä, agrologi |
| 911479 | insinööri, filosofian maisteri, rahatoimikamarin sihteeri | insinööri, filosofian maisteri |
| 911489 | diplomi-insinööri, rehtori, teollisuusneuvos | diplomi-insinööri, rehtori |
| 911510 | maanviljelijä, liikemies, maallikkosaarnaaja | maanviljelijä, liikemies |
| 911511 | varatuomari, osastopäällikkö, kunnallisneuvos | varatuomari, osastopäällikkö |
| 911523 | agronomi, toiminnanjohtaja, maanviljelysneuvos | agronomi, toiminnanjohtaja |
| 911524 | filosofian lisensiaatti, professori, ylijohtaja | filosofian lisensiaatti, professori |
| 911532 | kirkkoherra, rovasti, filosofian maisteri | kirkkoherra, rovasti |
| 911537 | lakitieteen kandidaatti, pankinjohtaja, senaattori | lakitieteen kandidaatti, pankinjohtaja |
| 911539 | kirkkoherra, kirkkoneuvos, teologian tohtori h.c. | kirkkoherra, kirkkoneuvos |
| 911547 | senaattori, professori, Tasavallan Presidentti | senaattori, professori |
| 911567 | emäntä, terveydenhoitaja, kunnallisneuvos | emäntä, terveydenhoitaja |
| 911590 | professori, senaattori, ministeri | professori, senaattori |
| 911609 | maanviljelijä, liikemies, kunnallisneuvos | maanviljelijä, liikemies |
| 911610 | lääketieteen lisensiaatti, filosofian maisteri, tilanomistaja | lääketieteen lisensiaatti, filosofian maisteri |
| 911632 | kihlakunnantuomari, laamanni, vapaaherra | kihlakunnantuomari, laamanni |
| 911634 | professori, ylipormestari, kansleri | professori, ylipormestari |
| 911641 | maanviljelijä, director cantus, kunnallisneuvos | maanviljelijä, director cantus |
| 911654 | ekonomi, toimitusjohtaja, teollisuusneuvos | ekonomi, toimitusjohtaja |
| 911658 | varatuomari, pääjohtaja, kaupunkineuvos | varatuomari, pääjohtaja |
| 911660 | varatuomari, kaupunginjohtaja, majuri evp. | varatuomari, kaupunginjohtaja |
| 911674 | pienviljelijä, muurari, kirvesmies | pienviljelijä, muurari |
| 911682 | filosofian kandidaatti, lehtori, kouluneuvos | filosofian kandidaatti, lehtori |
| 911696 | kapteeni evp., maanviljelijä, puutarhuri | kapteeni evp., maanviljelijä |
| 911704 | maanviljelijä, pankinjohtaja, kunnallisneuvos | maanviljelijä, pankinjohtaja |
| 911731 | filosofian maisteri, yliasiamies, ministeri | filosofian maisteri, yliasiamies |
| 911734 | maanviljelijä, herastuomari, kunnallisneuvos | maanviljelijä, herastuomari |
| 911739 | agronomi, pääjohtaja, maanviljelysneuvos | agronomi, pääjohtaja |
| 911743 | insinööri, toimitusjohtaja, vuorineuvos | insinööri, toimitusjohtaja |
| 911744 | filosofian maisteri, lehtori, opetusneuvos | filosofian maisteri, lehtori |
| 911749 | kirkkoherra, lääninrovasti, professori | kirkkoherra, lääninrovasti |
| 911750 | maanviljelijä, pankinjohtaja, kunnallisneuvos | maanviljelijä, pankinjohtaja |
| 911753 | sanomalehdentoimittaja, kirjailija, filosofian tohtori h.c. | sanomalehdentoimittaja, kirjailija |
| 911762 | professori, senaattori, kansleri | professori, senaattori |
| 911769 | filosofian maisteri, pääjohtaja, kirjailija | filosofian maisteri, pääjohtaja |
| 911770 | filosofian maisteri, agronomi, ministeri | filosofian maisteri, agronomi |
| 911791 | ylitirehtööri, vapaaherra, valtioneuvos | ylitirehtööri, vapaaherra |
| 911796 | kansakoulunopettaja, kouluneuvos, filosofian tohtori h.c. | kansakoulunopettaja, kouluneuvos |

### `members.mp_ended_date` (1)

| person_id | old | new |
|---|---|---|
| 920 | NULL | 2019-04-16 |

### `members.minister` (7)

| person_id | old | new |
|---|---|---|
| 947 | 0 | 1 |
| 1282 | 0 | 1 |
| 1299 | 0 | 1 |
| 1306 | 0 | 1 |
| 1334 | 0 | 1 |
| 1388 | 0 | 1 |
| 1417 | 0 | 1 |

### `member_terms` (9 persons; rows 3427 → 3418)

Columns: start_date, end_date. Rows compared as a multiset per person.

| person_id | old rows not in new | new rows not in old |
|---|---|---|
| 910373 | 1914-02-02 1917-04-03<br>1917-04-13 1917-10-31 | 1914-02-02 1917-10-31 |
| 910424 | 1920-11-23 1922-09-04<br>1922-09-05 1923-10-17 | 1920-11-23 1923-10-17 |
| 910533 | 1917-04-04 1918-09-25<br>1918-11-05 1924-03-29 | 1917-04-04 1924-03-29 |
| 910775 | 1907-05-22 1917-04-03<br>1917-11-01 1918-05-16 | 1907-05-22 1918-05-16 |
| 911003 | 1914-02-02 1917-04-03<br>1917-04-04 1917-10-31 | 1914-02-02 1917-10-31 |
| 911109 | 1908-08-01 1917-04-03<br>1917-04-04 1918-09-25 | 1908-08-01 1918-09-25 |
| 911215 | 1914-02-02 1917-04-03<br>1917-04-04 1918-10-10 | 1914-02-02 1918-10-10 |
| 911257 | 1914-02-02 1917-04-03<br>1917-04-04 1917-06-22 | 1914-02-02 1917-06-22 |
| 911643 | 1914-02-02 1917-04-03<br>1917-11-01 1918-05-16 | 1914-02-02 1918-05-16 |

### `member_districts` (37 persons; rows 3785 → 3777)

Columns: code, name, start_date, end_date, is_current. Rows compared as a multiset per person.

| person_id | old rows not in new | new rows not in old |
|---|---|---|
| 147 | oul04 Oulun vaalipiiri 1999-03-24 2009-07-13 0 | oul04 Oulun vaalipiiri 1999-03-24 2011-04-19 0 |
| 163 | hel01 Helsingin kaupungin vaalipiiri 1978-09-22 1995-03-23 0 | hel01 Helsingin kaupungin vaalipiiri 1978-09-26 1995-03-23 0 |
| 165 | uus02 Uudenmaan vaalipiiri 1999-03-24 2004-07-20 0 | uus02 Uudenmaan vaalipiiri 1999-03-24 2007-03-20 0 |
| 189 | hel02 Helsingin vaalipiiri 2003-03-19 2004-07-20 0 | hel02 Helsingin vaalipiiri 2003-03-19 2007-03-20 0 |
| 207 | vars01 Turun läänin eteläinen vaalipiiri 1982-09-24 1996-11-18 0 | vars01 Turun läänin eteläinen vaalipiiri 1982-09-24 1999-03-23 0 |
| 298 | oul03 Oulun läänin vaalipiiri 1978-09-19 1995-03-23 0 | oul03 Oulun läänin vaalipiiri 1978-08-01 1995-03-23 0 |
| 300 | uus01 Uudenmaan läänin vaalipiiri 1991-03-22 1995-04-03 0<br>uus02 Uudenmaan vaalipiiri 1999-03-24 1999-03-30 0<br>lap02 Lapin vaalipiiri 2015-04-22 2015-04-29 0<br>lap02 Lapin vaalipiiri 2018-06-12 2019-04-16 0 | lap02 Lapin vaalipiiri 2015-04-22 2019-04-16 0<br>uus02 Uudenmaan vaalipiiri 1999-03-24 2003-03-18 0<br>uus01 Uudenmaan läänin vaalipiiri 1991-03-22 1999-03-23 0 |
| 312 | vars01 Turun läänin eteläinen vaalipiiri 1989-10-03 1991-03-21 0 | vars01 Turun läänin eteläinen vaalipiiri 1989-10-01 1991-03-21 0 |
| 352 | hel01 Helsingin kaupungin vaalipiiri 1991-03-23 1995-03-23 0<br>uus02 Uudenmaan vaalipiiri 2003-03-19 2009-07-13 0 | uus02 Uudenmaan vaalipiiri 2003-03-19 2011-04-19 0<br>hel01 Helsingin kaupungin vaalipiiri 1991-03-22 1995-03-23 0 |
| 355 | hel01 Helsingin kaupungin vaalipiiri 1991-03-22 1996-11-18 0 | hel01 Helsingin kaupungin vaalipiiri 1991-03-22 1999-03-23 0 |
| 363 | pirk02 Pirkanmaan vaalipiiri 1999-03-24 2004-07-20 0 | pirk02 Pirkanmaan vaalipiiri 1999-03-24 2007-03-20 0 |
| 432 | uus01 Uudenmaan läänin vaalipiiri 1993-09-07 1995-03-23 0 | uus01 Uudenmaan läänin vaalipiiri 1993-08-01 1995-03-23 0 |
| 441 | hel01 Helsingin kaupungin vaalipiiri 1994-05-01 1996-11-18 0 | hel01 Helsingin kaupungin vaalipiiri 1994-05-01 1999-03-23 0 |
| 457 | vars02 Varsinais-Suomen vaalipiiri 1999-03-24 2004-07-20 0 | vars02 Varsinais-Suomen vaalipiiri 1999-03-24 2007-03-20 0 |
| 502 | lap02 Lapin vaalipiiri 1999-03-24 2004-07-20 0 | lap02 Lapin vaalipiiri 1999-03-24 2007-03-20 0 |
| 767 | uus02 Uudenmaan vaalipiiri 2003-03-19 2009-07-13 0<br>uus02 Uudenmaan vaalipiiri 2011-04-20 2019-04-16 0 | uus02 Uudenmaan vaalipiiri 2003-03-19 2019-04-16 0 |
| 775 | uus02 Uudenmaan vaalipiiri 2003-03-19 2003-03-27 0<br>uus02 Uudenmaan vaalipiiri 2004-07-21 2015-04-21 0 | uus02 Uudenmaan vaalipiiri 2003-03-19 2015-04-21 0 |
| 939 | saka01 Savo-Karjalan vaalipiiri 2015-04-22 2018-02-28 0 | saka01 Savo-Karjalan vaalipiiri 2015-04-22 2019-04-16 0 |
| 957 | kes03 Keski-Suomen vaalipiiri 2007-03-21 2014-06-30 0 | kes03 Keski-Suomen vaalipiiri 2007-03-21 2015-04-21 0 |
| 962 | oul04 Oulun vaalipiiri 2007-03-21 2018-06-17 0 | oul04 Oulun vaalipiiri 2007-03-21 2019-04-16 0 |
| 1107 | kes03 Keski-Suomen vaalipiiri 2011-04-20 2019-07-01 0 | kes03 Keski-Suomen vaalipiiri 2011-04-20 2023-04-04 0 |
| 910034 | kym01 Kymen läänin vaalipiiri 1956-06-03 1975-09-26 0 | kym01 Kymen läänin vaalipiiri 1956-03-06 1975-09-26 0 |
| 910099 | sat01 Turun läänin pohjoinen vaalipiiri 1962-02-20 1979-03-23 0 | sat01 Turun läänin pohjoinen vaalipiiri 1962-02-20 1978-09-29 0 |
| 910415 | lam01 Lapin vaalipiiri 1908-08-01 1909-05-31 0 | lam01 Lapinmaan vaalipiiri 1908-08-01 1909-05-31 0 |
| 910424 | vaa02 Vaasan läänin eteläinen vaalipiiri 1920-11-23 1922-09-04 0<br>vaa02 Vaasan läänin eteläinen vaalipiiri 1922-09-05 1924-04-30 0 | vaa02 Vaasan läänin eteläinen vaalipiiri 1920-11-23 1923-10-17 0 |
| 910458 | — | vars01 Turun läänin eteläinen vaalipiiri 1919-04-01 1920-10-18 0 |
| 910533 | kyl03 Viipurin läänin läntinen vaalipiiri 1917-04-04 1918-09-25 0<br>kyl03 Viipurin läänin läntinen vaalipiiri 1918-11-05 1924-03-29 0 | kyl03 Viipurin läänin läntinen vaalipiiri 1917-04-04 1924-03-29 0 |
| 910534 | uus01 Uudenmaan läänin vaalipiiri 1937-02-01 1939-08-31 0 | uus01 Uudenmaan läänin vaalipiiri 1937-02-04 1939-08-31 0 |
| 910664 | vaa01 Vaasan läänin pohjoinen vaalipiiri 1929-08-01 1930-10-20 0 | vaa01 Vaasan läänin pohjoinen vaalipiiri 1929-08-01 1930-02-25 0 |
| 910969 | vaa03 Vaasan läänin vaalipiiri 1966-04-05 1983-03-25 0 | vaa03 Vaasan läänin vaalipiiri 1966-04-05 1983-02-02 0 |
| 911003 | uus01 Uudenmaan läänin vaalipiiri 1914-02-02 1917-04-03 0<br>uus01 Uudenmaan läänin vaalipiiri 1917-04-04 1917-10-31 0 | uus01 Uudenmaan läänin vaalipiiri 1914-02-02 1917-10-31 0 |
| 911109 | vaa02 Vaasan läänin eteläinen vaalipiiri 1908-08-01 1917-04-03 0<br>vaa02 Vaasan läänin eteläinen vaalipiiri 1917-04-04 1918-09-25 0 | vaa02 Vaasan läänin eteläinen vaalipiiri 1908-08-01 1918-09-25 0 |
| 911196 | kyl02 Kymen läänin itäinen vaalipiiri 1945-04-06 1947-07-21 0 | kyl02 Kymen läänin itäinen vaalipiiri 1945-04-06 1948-07-21 0 |
| 911215 | psav01 Kuopion läänin läntinen vaalipiiri 1914-02-02 1917-04-03 0<br>psav01 Kuopion läänin läntinen vaalipiiri 1917-04-04 1918-10-10 0 | psav01 Kuopion läänin läntinen vaalipiiri 1914-02-02 1918-10-10 0 |
| 911257 | psav01 Kuopion läänin läntinen vaalipiiri 1914-02-02 1917-04-03 0<br>psav01 Kuopion läänin läntinen vaalipiiri 1917-04-04 1917-06-22 0 | psav01 Kuopion läänin läntinen vaalipiiri 1914-02-02 1917-06-22 0 |
| 911606 | lam01 Lapin vaalipiiri 1907-05-22 1908-07-31 0 | lam01 Lapinmaan vaalipiiri 1907-05-22 1908-07-31 0 |
| 911744 | sat01 Turun läänin pohjoinen vaalipiiri 1920-10-19 1922-09-04 0 | sat01 Turun läänin pohjoinen vaalipiiri 1920-10-09 1922-09-04 0 |

### `member_groups` (121 persons; rows 3652 → 3652)

Columns: code, name, start_date, end_date, is_current. Rows compared as a multiset per person.

| person_id | old rows not in new | new rows not in old |
|---|---|---|
| 156 | vas01 Vasemmistoliiton eduskuntaryhmä 1968-05-24 1986-06-04 0 | vas01 Suomen kansan demokraattisen liiton eduskuntaryhmä 1968-05-24 1986-06-04 0 |
| 182 | vas01 Vasemmistoliiton eduskuntaryhmä 1979-03-24 1986-06-04 0 | vas01 Suomen kansan demokraattisen liiton eduskuntaryhmä 1979-03-24 1986-06-04 0 |
| 272 | vas01 Vasemmistoliiton eduskuntaryhmä 1975-09-27 1986-06-04 0 | vas01 Suomen kansan demokraattisen liiton eduskuntaryhmä 1975-09-27 1986-06-04 0 |
| 280 | vas01 Vasemmistoliiton eduskuntaryhmä 1975-09-27 1983-03-25 0 | vas01 Suomen kansan demokraattisen liiton eduskuntaryhmä 1975-09-27 1983-03-25 0 |
| 290 | vas01 Vasemmistoliiton eduskuntaryhmä 1975-09-27 1983-03-25 0 | vas01 Suomen kansan demokraattisen liiton eduskuntaryhmä 1975-09-27 1983-03-25 0 |
| 306 | ps01 Perussuomalaisten eduskuntaryhmä 1983-03-26 1987-03-20 0<br>ps01 Perussuomalaisten eduskuntaryhmä 1989-05-16 1991-03-21 0 | ps01 Suomen maaseudun puolueen eduskuntaryhmä 1983-03-26 1987-03-20 0<br>ps01 Suomen maaseudun puolueen eduskuntaryhmä 1989-05-16 1991-03-21 0 |
| 399 | kd01 Kristillisdemokraattinen eduskuntaryhmä 1991-03-22 1995-03-23 0 | kd01 Kristillisen liiton eduskuntaryhmä 1991-03-22 1995-03-23 0 |
| 444 | vas01 Vasemmistoliiton eduskuntaryhmä 1979-03-24 1986-06-04 0 | vas01 Suomen kansan demokraattisen liiton eduskuntaryhmä 1979-03-24 1986-06-04 0 |
| 910053 | kesk01 Keskustan eduskuntaryhmä 1960-09-15 1962-02-19 0 | kesk01 Maalaisliiton eduskuntaryhmä 1960-09-15 1962-02-19 0 |
| 910145 | kesk01 Keskustan eduskuntaryhmä 1954-03-29 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1954-03-29 1958-07-21 0 |
| 910193 | kesk01 Keskustan eduskuntaryhmä 1955-09-13 1962-02-19 0 | kesk01 Maalaisliiton eduskuntaryhmä 1955-09-13 1962-02-19 0 |
| 910254 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 910261 | kok01 Suomalainen puolue 1909-06-01 1909-10-05 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1909-10-05 0 |
| 910270 | kok01 Suomalainen puolue 1909-06-01 1910-09-23 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-09-23 0 |
| 910298 | lkp01 Kansallinen edistyspuolue 1945-04-06 1951-07-20 0 | lkp01 Liberaalisen kansanpuolueen eduskuntaryhmä 1945-04-06 1951-07-20 0 |
| 910328 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 910347 | kok01 Suomalainen puolue 1908-08-01 1909-05-31 0<br>kok01 Suomalainen puolue 1910-10-08 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1909-05-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-10-08 1911-01-31 0 |
| 910377 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 910382 | kok01 Suomalainen puolue 1910-04-12 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-04-12 1917-04-03 0 |
| 910388 | kok01 Suomalainen puolue 1909-06-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1911-01-31 0 |
| 910397 | kok01 Suomalainen puolue 1908-08-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1910-02-28 0 |
| 910404 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 910408 | kok01 Suomalainen puolue 1908-08-01 1910-02-28 0<br>kok01 Suomalainen puolue 1911-02-01 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1910-02-28 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1917-10-31 0 |
| 910415 | kok01 Suomalainen puolue 1908-08-01 1909-05-31 0<br>kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1909-05-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 910418 | kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 910431 | kesk01 Keskustan eduskuntaryhmä 1945-04-06 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1945-04-06 1958-07-21 0 |
| 910460 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 910467 | kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 910475 | kok01 Suomalainen puolue 1914-02-02 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-10-31 0 |
| 910480 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 910489 | kok01 Suomalainen puolue 1909-06-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0 |
| 910490 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0<br>kok01 Suomalainen puolue 1910-03-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1911-01-31 0 |
| 910494 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0<br>kok01 Suomalainen puolue 1909-06-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0 |
| 910507 | kok01 Suomalainen puolue 1909-06-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1914-02-01 0 |
| 910571 | kok01 Suomalainen puolue 1911-02-01 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1917-04-03 0 |
| 910574 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 910576 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 910577 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 910615 | ps01 Perussuomalaisten eduskuntaryhmä 1979-03-24 1987-03-20 0 | ps01 Suomen maaseudun puolueen eduskuntaryhmä 1979-03-24 1987-03-20 0 |
| 910643 | kok01 Suomalainen puolue 1910-03-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1914-02-01 0 |
| 910679 | lkp01 Suomen kansanpuolue 1936-09-01 1939-08-31 0 | lkp01 Kansallinen edistyspuolue 1936-09-01 1939-08-31 0 |
| 910695 | lkp01 Liberaalisen kansanpuolueen eduskuntaryhmä 1948-07-22 1958-07-21 0 | lkp01 Suomen kansanpuolue 1948-07-22 1958-07-21 0 |
| 910700 | kesk01 Keskustan eduskuntaryhmä 1951-07-21 1954-03-28 0<br>kesk01 Keskustan eduskuntaryhmä 1956-02-21 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1951-07-21 1954-03-28 0<br>kesk01 Maalaisliiton eduskuntaryhmä 1956-02-21 1958-07-21 0 |
| 910701 | lkp01 Kansallinen edistyspuolue 1943-01-25 1951-07-20 0 | lkp01 Liberaalisen kansanpuolueen eduskuntaryhmä 1943-01-25 1951-07-20 0 |
| 910734 | kesk01 Keskustan eduskuntaryhmä 1945-04-06 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1945-04-06 1958-07-21 0 |
| 910746 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 910749 | kok01 Suomalainen puolue 1907-05-22 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1910-02-28 0 |
| 910753 | kesk01 Keskustan eduskuntaryhmä 1939-09-01 1945-04-05 0 | kesk01 Maalaisliiton eduskuntaryhmä 1939-09-01 1945-04-05 0 |
| 910756 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0<br>kok01 Suomalainen puolue 1910-03-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1914-02-01 0 |
| 910809 | kok01 Suomalainen puolue 1917-04-04 1918-11-04 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1918-11-04 0 |
| 910814 | kok01 Suomalainen puolue 1909-06-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0 |
| 910853 | kok01 Suomalainen puolue 1907-05-22 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1911-01-31 0 |
| 910858 | kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 910872 | kok01 Suomalainen puolue 1907-05-22 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1914-02-01 0 |
| 910878 | kesk01 Keskustan eduskuntaryhmä 1945-04-06 1951-07-20 0<br>kesk01 Keskustan eduskuntaryhmä 1954-03-29 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1945-04-06 1951-07-20 0<br>kesk01 Maalaisliiton eduskuntaryhmä 1954-03-29 1958-07-21 0 |
| 910885 | kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 910943 | kesk01 Keskustan eduskuntaryhmä 1951-07-21 1954-03-28 0 | kesk01 Maalaisliiton eduskuntaryhmä 1951-07-21 1954-03-28 0 |
| 910945 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 910991 | kok01 Suomalainen puolue 1907-05-22 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1917-10-31 0 |
| 911000 | kok01 Suomalainen puolue 1918-05-28 1918-11-04 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1918-05-28 1918-11-04 0 |
| 911025 | kok01 Suomalainen puolue 1909-06-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1911-01-31 0 |
| 911048 | lkp01 Liberaalisen kansanpuolueen eduskuntaryhmä 1954-03-29 1958-07-21 0 | lkp01 Suomen kansanpuolue 1954-03-29 1958-07-21 0 |
| 911095 | kok01 Suomalainen puolue 1907-05-22 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1910-02-28 0 |
| 911098 | kok01 Suomalainen puolue 1909-06-01 1910-02-28 0<br>kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 911148 | kok01 Suomalainen puolue 1910-04-01 1910-04-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-04-01 1910-04-01 0 |
| 911165 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 911170 | kok01 Suomalainen puolue 1909-06-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0 |
| 911175 | kok01 Suomalainen puolue 1910-03-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1911-01-31 0 |
| 911181 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 911186 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0<br>kok01 Suomalainen puolue 1910-03-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1914-02-01 0 |
| 911198 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 911200 | kok01 Suomalainen puolue 1909-06-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0 |
| 911203 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 911205 | kok01 Suomalainen puolue 1907-05-22 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1910-02-28 0 |
| 911270 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 911310 | kok01 Suomalainen puolue 1908-08-01 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1909-05-31 0 |
| 911311 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 911322 | kok01 Suomalainen puolue 1907-05-22 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1910-02-28 0 |
| 911329 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 911339 | kok01 Suomalainen puolue 1907-05-22 1910-03-20 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1910-03-20 0 |
| 911340 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 911345 | kok01 Suomalainen puolue 1910-03-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1914-02-01 0 |
| 911346 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 911367 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0<br>kok01 Suomalainen puolue 1910-03-01 1912-01-16 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1912-01-16 0 |
| 911386 | kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 911403 | kesk01 Keskustan eduskuntaryhmä 1955-09-13 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1955-09-13 1958-07-21 0 |
| 911412 | kesk01 Keskustan eduskuntaryhmä 1948-07-22 1962-02-19 0 | kesk01 Maalaisliiton eduskuntaryhmä 1948-07-22 1962-02-19 0 |
| 911413 | kok01 Suomalainen puolue 1909-10-26 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-10-26 1910-02-28 0 |
| 911417 | kok01 Suomalainen puolue 1914-02-02 1918-03-29 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1918-03-29 0 |
| 911432 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 911437 | kesk01 Maalaisliiton eduskuntaryhmä 1945-01-09 1945-04-05 0 | lkp01 Kansallinen edistyspuolue 1945-01-09 1945-04-05 0 |
| 911465 | kok01 Suomalainen puolue 1908-08-01 1909-02-15 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1909-02-15 0 |
| 911466 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 911486 | kok01 Suomalainen puolue 1909-06-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1911-01-31 0 |
| 911508 | kesk01 Keskustan eduskuntaryhmä 1954-03-29 1962-02-19 0 | kesk01 Maalaisliiton eduskuntaryhmä 1954-03-29 1962-02-19 0 |
| 911509 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0<br>kok01 Suomalainen puolue 1909-06-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1914-02-01 0 |
| 911510 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 911524 | kok01 Suomalainen puolue 1907-05-22 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1911-01-31 0 |
| 911600 | kok01 Suomalainen puolue 1917-04-04 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1917-04-04 1917-10-31 0 |
| 911606 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 911612 | kesk01 Keskustan eduskuntaryhmä 1945-04-06 1958-07-21 0 | kesk01 Maalaisliiton eduskuntaryhmä 1945-04-06 1958-07-21 0 |
| 911629 | kok01 Suomalainen puolue 1907-05-22 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1914-02-01 0 |
| 911636 | kok01 Suomalainen puolue 1907-05-22 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1914-02-01 0 |
| 911638 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 911641 | kok01 Suomalainen puolue 1908-08-01 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1908-08-01 1909-05-31 0 |
| 911676 | kok01 Suomalainen puolue 1907-05-22 1917-10-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1917-10-31 0 |
| 911678 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0<br>kok01 Suomalainen puolue 1910-03-01 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1917-04-03 0 |
| 911704 | kok01 Suomalainen puolue 1910-03-01 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1917-04-03 0 |
| 911711 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 911714 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0 |
| 911745 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0<br>kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 911763 | kok01 Suomalainen puolue 1909-06-01 1910-02-28 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1909-06-01 1910-02-28 0 |
| 911772 | kok01 Suomalainen puolue 1907-05-22 1910-02-28 0<br>kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1910-02-28 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 911773 | kok01 Suomalainen puolue 1912-03-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1912-03-01 1914-02-01 0 |
| 911776 | kok01 Suomalainen puolue 1910-03-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1911-01-31 0 |
| 911781 | kok01 Suomalainen puolue 1914-02-02 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1914-02-02 1917-04-03 0 |
| 911786 | kok01 Suomalainen puolue 1907-05-22 1908-07-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1908-07-31 0 |
| 911788 | kok01 Suomalainen puolue 1907-05-22 1917-04-03 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1917-04-03 0 |
| 911790 | kok01 Suomalainen puolue 1911-02-01 1914-02-01 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1911-02-01 1914-02-01 0 |
| 911791 | kok01 Suomalainen puolue 1907-05-22 1909-05-31 0<br>kok01 Suomalainen puolue 1910-03-01 1911-01-31 0 | kok01 Kansallisen kokoomuksen eduskuntaryhmä 1907-05-22 1909-05-31 0<br>kok01 Kansallisen kokoomuksen eduskuntaryhmä 1910-03-01 1911-01-31 0 |
| 911812 | lk01 NULL 1984-07-16 1987-03-20 0 | lk01 Liisa Kulhian eduskuntaryhmä 1984-07-16 1987-03-20 0 |

### `member_minister_posts` (19 persons; rows 1315 → 1315)

Columns: title, cabinet, start_date, end_date. Rows compared as a multiset per person.

| person_id | old rows not in new | new rows not in old |
|---|---|---|
| 142 | ministeri opetusministeriössä Sorsa IV 1983 1987 | ministeri opetusministeriössä Sorsa IV 1983-01-01 1987-12-31 |
| 169 | työvoimaministeri Sorsa IV 1983 1987 | työvoimaministeri Sorsa IV 1983-01-01 1987-12-31 |
| 176 | sosiaali- ja terveysministeri Sorsa 1972 1975<br>toinen valtiovarainministeri Paasio II 1972 1972 | sosiaali- ja terveysministeri Sorsa 1972-01-01 1975-12-31<br>toinen valtiovarainministeri Paasio II 1972-01-01 1972-12-31 |
| 923 | pohjoismaisen yhteistyön ja tasa-arvon ministeri Marin 2019-12-10 2023-06-19 | pohjoismaisen yhteistyön ja tasa-arvon ministeri Marin 2019-12-10 2023-06-20 |
| 910007 | toinen valtiovarainministeri Paasio 1966 1968<br>toinen valtiovarainministeri Koivisto 1968 1970 | toinen valtiovarainministeri Paasio 1966-01-01 1968-12-31<br>toinen valtiovarainministeri Koivisto 1968-01-01 1970-12-31 |
| 910013 | liikenneministeri Sorsa III 1982 1983 | liikenneministeri Sorsa III 1982-01-01 1983-12-31 |
| 910107 | toinen valtiovarainministeri Sorsa 1972 1975 | toinen valtiovarainministeri Sorsa 1972-01-01 1975-12-31 |
| 910226 | sosiaaliministeri Linkomies 1943 1944<br>sosiaaliministeri Hackzell 1944 1944<br>salkuton ministeri Fagerholm 1948 1948<br>toinen valtiovarainministeri Fagerholm 1948 1949<br>ministeri valtioneuvoston kansliassa Fagerholm 1948 1949<br>sosiaaliministeri Fagerholm 1949 1950 | ministeri valtioneuvoston kansliassa Fagerholm 1948-01-01 1949-12-31<br>salkuton ministeri Fagerholm 1948-01-01 1948-12-31<br>sosiaaliministeri Linkomies 1943-01-01 1944-12-31<br>sosiaaliministeri Hackzell 1944-01-01 1944-12-31<br>sosiaaliministeri Fagerholm 1949-01-01 1950-12-31<br>toinen valtiovarainministeri Fagerholm 1948-01-01 1949-12-31 |
| 910234 | oikeusministeri Cajander III 1937 1938 | oikeusministeri Cajander III 1937-01-01 1938-12-31 |
| 910243 | kulkulaitosten ja yleisten töiden ministeri Koivisto 1968 1970<br>liikenneministeri Koivisto 1970 1970<br>työvoimaministeri Miettunen II 1975 1976 | kulkulaitosten ja yleisten töiden ministeri Koivisto 1968-01-01 1970-12-31<br>liikenneministeri Koivisto 1970-01-01 1970-12-31<br>työvoimaministeri Miettunen II 1975-01-01 1976-12-31 |
| 910269 | II kulkulaitosten ja yleisten töiden ministeri Rangell 1941 1943 | II kulkulaitosten ja yleisten töiden ministeri Rangell 1941-01-01 1943-12-31 |
| 910271 | II kulkulaitosten ja yleisten töiden ministeri Kuuskoski 1958 1958 | II kulkulaitosten ja yleisten töiden ministeri Kuuskoski 1958-01-01 1958-12-31 |
| 910274 | II maatalousministeri Sukselainen II 1959 1961 | II maatalousministeri Sukselainen II 1959-01-01 1961-12-31 |
| 910297 | kauppa- ja teollisuusministeri Karjalainen II 1970 1971<br>ministeri sosiaali- ja terveysministeriössä Karjalainen II 1970 1971<br>kauppa- ja teollisuusministeri Miettunen III 1976 1977<br>ministeri kauppa- ja teollisuusministeriössä Sorsa III 1982 1983 | kauppa- ja teollisuusministeri Karjalainen II 1970-01-01 1971-12-31<br>kauppa- ja teollisuusministeri Miettunen III 1976-01-01 1977-12-31<br>ministeri kauppa- ja teollisuusministeriössä Sorsa III 1982-01-01 1983-12-31<br>ministeri sosiaali- ja terveysministeriössä Karjalainen II 1970-01-01 1971-12-31 |
| 910305 | sisäasiainministeri Sunila II 1931 1932<br>salkuton ministeri Cajander III 1939 1939<br>sisäasiainministeri Ryti 1939 1940<br>sisäasiainministeri Ryti II 1940 1941<br>sisäasiainministeri Rangell 1941 1941 | salkuton ministeri Cajander III 1939-01-01 1939-12-31<br>sisäasiainministeri Sunila II 1931-01-01 1932-12-31<br>sisäasiainministeri Ryti 1939-01-01 1940-12-31<br>sisäasiainministeri Ryti II 1940-01-01 1941-12-31<br>sisäasiainministeri Rangell 1941-01-01 1941-12-31 |
| 910952 | salkuton ministeri Kallio III 1929 1929<br>II sosiaaliministeri Kallio III 1929 1930 | II sosiaaliministeri Kallio III 1929-01-01 1930-12-31<br>salkuton ministeri Kallio III 1929-01-01 1929-12-31 |
| 911125 | liikenneministeri Paasio II 1972 1972<br>työvoimaministeri Sorsa 1972 1975 | liikenneministeri Paasio II 1972-01-01 1972-12-31<br>työvoimaministeri Sorsa 1972-01-01 1975-12-31 |
| 911253 | puolustusministeri Sorsa IV 1983 1987 | puolustusministeri Sorsa IV 1983-01-01 1987-12-31 |
| 911594 | vt. sisäasiainministeri Tanner 1927 1927 | vt. sisäasiainministeri Tanner 1927-01-01 1927-12-31 |

## directions

All 10 362 votes recomputed. 4 differ in any of `jaa_label`, `ei_label`,
`direction_source`, `direction_note`, `evidence`; no label changed.

| vote_id | minutes_id | vote | column | old | new |
|---|---|---|---|---|---|
| 51454 | PR 73/2023 rd | 21 | `direction_note` | not_in_minutes_or_ambiguous | minutes_missing |
| 43904 | PR 80/2019 rd | 1 | `direction_note` | not_in_minutes_or_ambiguous | minutes_missing |
| 45299 | PTK 104/2020 vp | 35 | `evidence` | Mietintö ”jaa”, Arja Juvosen ehdotus 2 ”ei” . Äänestyksen tulos: jaa 31, ei 16; poissa 152 (äänestys 35) | Mietintö ”jaa”, Arja Juvosen ehdotus 2 ”ei”. Äänestyksen tulos: jaa 31, ei 16; poissa 152 (äänestys 35) |
| 45207 | PTK 96/2020 vp | 3 | `evidence` | Mietintö ”jaa”, Sanni Grahn-Laasosen ehdotus ”ei” . Äänestyksen tulos: jaa 40, ei 14; poissa 145 (äänestys 3) | Mietintö ”jaa”, Sanni Grahn-Laasosen ehdotus ”ei”. Äänestyksen tulos: jaa 40, ei 14; poissa 145 (äänestys 3) |
