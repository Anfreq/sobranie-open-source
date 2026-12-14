/* ==== Русские и украинские названия мест для поиска (офлайн) ====
   Photon почти не знает русских названий: «Штутгарт» находил кафе в Минске, «Киев» — деревни Киево (проверено на реальном
   сервисе 01.12.2026). Поэтому частые названия переводим в латиницу сами, до запроса; остальное на кириллице ищется
   кнопкой «Найти точно» через Nominatim (он русские названия понимает). Ключи — в нижнем регистре, ё → е. */
const EXO=(()=>{const m={};const add=(lat,...ru)=>ru.forEach(r=>m[r]=lat);
  // страны
  add('Deutschland','германия','німеччина');add('Österreich','австрия','австрія');add('Schweiz','швейцария','швейцарія');
  add('Україна','украина','україна');add('Россия','россия','росія');add('Беларусь','беларусь','белоруссия','білорусь');
  add('Polska','польша','польща');add('Česko','чехия','чехія');add('Nederland','нидерланды','голландия','нідерланди');
  add('België','бельгия','бельгія');add('France','франция','франція');add('Italia','италия','італія');add('España','испания','іспанія');
  add('Portugal','португалия','португалія');add('United Kingdom','великобритания','англия','британія','велика британія');
  add('Ireland','ирландия','ірландія');add('Danmark','дания','данія');add('Sverige','швеция','швеція');add('Norge','норвегия','норвегія');
  add('Suomi','финляндия','фінляндія');add('Eesti','эстония','естонія');add('Latvija','латвия','латвія');add('Lietuva','литва');
  add('Moldova','молдова','молдавия');add('România','румыния','румунія');add('Magyarország','венгрия','угорщина');
  add('Slovensko','словакия','словаччина');add('Bulgaria','болгария','болгарія');add('Ελλάδα','греция','греція');
  add('Türkiye','турция','туреччина');add('Србија','сербия','сербія');add('Hrvatska','хорватия','хорватія');
  add('საქართველო','грузия','грузія');add('Հայաստան','армения','вірменія');add('Azərbaycan','азербайджан');
  add('Қазақстан','казахстан');add('Oʻzbekiston','узбекистан');add('Кыргызстан','киргизия','кыргызстан');
  add('Israel','израиль','ізраїль');add('United States','сша','америка','соединенные штаты');add('Canada','канада');
  add('Brasil','бразилия');add('Australia','австралия');add('中国','китай');add('日本','япония');add('India','индия');add('Egypt','египет');
  // земли Германии
  add('Schleswig-Holstein','шлезвиг-гольштейн','шлезвиг гольштейн');add('Hamburg','гамбург');add('Niedersachsen','нижняя саксония');
  add('Bremen','бремен');add('Nordrhein-Westfalen','северный рейн-вестфалия','северный рейн вестфалия','nrw','нрв');
  add('Hessen','гессен');add('Rheinland-Pfalz','рейнланд-пфальц');add('Saarland','саар','саарланд');
  add('Baden-Württemberg','баден-вюртемберг','баден вюртемберг');add('Bayern','бавария','баварія');add('Berlin','берлин','берлін');
  add('Brandenburg','бранденбург');add('Mecklenburg-Vorpommern','мекленбург-передняя померания','мекленбург');
  add('Sachsen','саксония');add('Sachsen-Anhalt','саксония-анхальт');add('Thüringen','тюрингия');
  // штаты и регионы
  add('California','калифорния','каліфорнія');add('Texas','техас');add('New York','нью-йорк','нью йорк');add('Florida','флорида');
  add('Washington','вашингтон');add('Ontario','онтарио');
  // города Германии
  add('Kiel','киль','кіль');add('Lübeck','любек');add('Flensburg','фленсбург');add('Neumünster','ноймюнстер');add('Rendsburg','рендсбург');
  add('Eckernförde','эккернферде');add('Hannover','ганновер');add('Köln','кельн');add('Düsseldorf','дюссельдорф');
  add('Dortmund','дортмунд');add('Essen','эссен');add('Duisburg','дуйсбург');add('Bochum','бохум');add('Bonn','бонн');
  add('Bielefeld','билефельд');add('Münster','мюнстер');add('Frankfurt am Main','франкфурт','франкфурт-на-майне');
  add('Stuttgart','штутгарт');add('München','мюнхен');add('Nürnberg','нюрнберг');add('Augsburg','аугсбург');
  add('Leipzig','лейпциг');add('Dresden','дрезден');add('Magdeburg','магдебург');add('Erfurt','эрфурт');add('Rostock','росток');
  add('Schwerin','шверин');add('Potsdam','потсдам');add('Mannheim','мангейм');add('Karlsruhe','карлсруэ');add('Freiburg im Breisgau','фрайбург');
  add('Heidelberg','гейдельберг');add('Wiesbaden','висбаден');add('Mainz','майнц');add('Kassel','кассель');add('Braunschweig','брауншвейг');
  add('Osnabrück','оснабрюк');add('Oldenburg','ольденбург');add('Wuppertal','вупперталь');add('Aachen','ахен');add('Regensburg','регенсбург');
  add('Ulm','ульм');add('Würzburg','вюрцбург');add('Saarbrücken','саарбрюккен');add('Gütersloh','гютерсло');add('Paderborn','падерборн');
  add('Pforzheim','пфорцхайм');add('Heilbronn','хайльбронн');add('Lahr','лар');add('Detmold','детмольд');add('Cloppenburg','клоппенбург');
  // Европа и СНГ
  add('Wien','вена','відень');add('Zürich','цюрих');add('Genève','женева');add('Bern','берн');add('Paris','париж');add('London','лондон');
  add('Amsterdam','амстердам');add('Brussel','брюссель');add('Roma','рим');add('Milano','милан');add('Madrid','мадрид');add('Barcelona','барселона');
  add('Lisboa','лиссабон');add('Praha','прага');add('Warszawa','варшава');add('Kraków','краков');add('Budapest','будапешт');
  add('București','бухарест');add('Sofia','софия');add('Athens','афины');add('İstanbul','стамбул');add('Helsinki','хельсинки');
  add('Stockholm','стокгольм');add('Oslo','осло');add('København','копенгаген');add('Tallinn','таллин','таллинн');add('Riga','рига');
  add('Vilnius','вильнюс');add('Київ','киев','київ');add('Харків','харьков','харків');add('Одеса','одесса','одеса');add('Львів','львов','львів');
  add('Дніпро','днепр','дніпро');add('Запоріжжя','запорожье','запоріжжя');add('Chișinău','кишинев','кишинёв');add('Мінск','минск','мінськ');
  add('Москва','москва');add('Санкт-Петербург','санкт-петербург','петербург','питер');add('Новосибирск','новосибирск');
  add('Екатеринбург','екатеринбург');add('Калининград','калининград');add('Тбилиси','тбилиси');add('Ереван','ереван');add('Baku','баку');
  add('Алматы','алматы','алма-ата');add('Астана','астана');add('Toshkent','ташкент');add('Бишкек','бишкек');
  add('Jerusalem','иерусалим','єрусалим');add('Tel Aviv','тель-авив');add('Bethlehem','вифлеем');add('Nazareth','назарет');
  // Америка и мир
  add('New York City','нью-йорк сити');add('Los Angeles','лос-анджелес');add('San Francisco','сан-франциско');add('Chicago','чикаго');
  add('Seattle','сиэтл');add('Sacramento','сакраменто');add('Toronto','торонто');add('Vancouver','ванкувер');add('Sydney','сидней');
  add('Beijing','пекин');add('Tokyo','токио');add('Dubai','дубай');add('Cairo','каир');
  // латинские написания, которые Photon связывает не с тем местом
  add('Київ','kyiv','kiev','kijev');add('Харків','kharkiv','kharkov');add('Одеса','odesa','odessa');add('Львів','lviv','lvov','lwiw');
  add('Дніпро','dnipro');add('Chișinău','chisinau','kischinau');
  return m})();
const hasCyr=q=>/[а-яёіїєґ]/i.test(q);
// перевод частого названия; «Штутгарт центр» → «Stuttgart центр» не делаем — только целое название или название + индекс/номер
function exoQ(q){const n=normQ(q).replace(/[,;]+/g,' ').replace(/\s+/g,' ').trim();if(EXO[n])return EXO[n];
  const m=n.match(/^(.+?)\s+(\d{4,6})$/)||n.match(/^(\d{4,6})\s+(.+)$/);if(m){const a=EXO[m[1]],b=EXO[m[2]];if(a)return a+' '+m[2];if(b)return m[1]+' '+b}
  return null}
window.__exoQ=exoQ;
