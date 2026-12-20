(function (global) {
  'use strict';

  const MODEL_LABEL = 'LiveDemo (GitHub Pages · tryb przeglądarkowy)';
  const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
  const LIMIT_PER_MINUTE = 10;
  const LIMIT_PER_DAY = 100;
  const CHUNK_SIZE = 650;
  const CHUNK_OVERLAP = 120;

  /* ==========================================================================
     Exact Sample PDF Texts (synchronized 1:1 with scripts/generate_sample_pdfs.py)
     ========================================================================== */

  const SAMPLE_DOCUMENTS = [
    {
      id: 'sample-cennik-uslug-it-2026',
      filename: 'Cennik_Uslug_IT_2026.pdf',
      size_bytes: 10731,
      is_sample: true,
      pages: [
        [
          'Cennik Usług IT i Wsparcia Chmurowego 2026',
          'NovaCloud Solutions Sp. z o.o. | Dokument ofertowy nr NC-2026-PL | Obowiązuje od 01.01.2026',
          '1. Pakiety abonamentowe opieki IT i SLA',
          'Poniższe pakiety obejmują stały nadzór nad infrastrukturą serwerową, chmurową oraz stanowiskami użytkowników, z gwarantowanymi czasami reakcji SLA:',
          '• Pakiet Starter – cena: 2 900 PLN netto / miesiąc. Przeznaczony dla firm do 25 użytkowników. Obejmuje monitoring infrastruktury 8x5, gwarantowany czas reakcji SLA do 8 godzin roboczych, 10 godzin prac administracyjnych w miesiącu oraz codzienny backup z retencją 14 dni.',
          '• Pakiet Business – cena: 6 500 PLN netto / miesiąc. Przeznaczony dla firm od 25 do 150 użytkowników. Obejmuje monitoring 24/7, gwarantowany czas reakcji SLA do 2 godzin dla incydentów krytycznych (P1) oraz 4 godzin dla incydentów wysokich (P2), 30 godzin prac administracyjnych miesięcznie, backup z retencją 30 dni oraz dedykowanego opiekuna klienta.',
          '• Pakiet Enterprise – cena: 14 900 PLN netto / miesiąc. Przeznaczony dla organizacji powyżej 150 użytkowników i systemów o krytycznym znaczeniu biznesowym. Obejmuje monitoring 24/7/365, gwarantowany czas reakcji SLA: 15 minut dla awarii krytycznych (P1) oraz 1 godzina dla zgłoszeń P2, gwarantowaną dostępność usług na poziomie 99,95% w skali roku, 80 godzin prac inżynierskich, nielimitowane konsultacje architektoniczne oraz replikację geo-redundancyjną z retencją kopii zapasowych przez 90 dni.',
          '2. Podsumowanie czasów reakcji SLA',
          'Starter: SLA 8 godzin roboczych (monitoring 8x5). Business: SLA 2 godziny P1 / 4 godziny P2 (monitoring 24/7). Enterprise: SLA 15 minut P1 / 1 godzina P2, dostępność 99,95% (24/7/365).',
        ].join('\n'),
        [
          '3. Migracja do chmury (AWS, Azure, GCP) i audyty',
          'Realizujemy kompleksowe migracje środowisk on-premise do chmury publicznej oraz hybrydowej z wykorzystaniem podejścia Infrastructure as Code (Terraform, Docker, Kubernetes):',
          '• Audyt gotowości chmurowej (Cloud Readiness Assessment): 8 500 PLN netto. Czas realizacji wynosi 5 dni roboczych i kończy się raportem kosztów TCO oraz mapą migracji.',
          '• Migracja środowiska małego (do 10 serwerów lub baz danych): 18 000 PLN netto. Obejmuje konfigurację sieci VPC, polityk IAM, backupu automatycznego oraz testów przełączenia.',
          '• Migracja środowiska średniego (11–40 serwerów, wdrożenie CI/CD oraz IaC): 42 000 PLN netto.',
          '• Migracja Enterprise (powyżej 40 serwerów, architektura High Availability / Disaster Recovery): wycena indywidualna rozpoczynająca się od 75 000 PLN netto.',
          '4. Stawki godzinowe za prace dodatkowe (Time & Materials)',
          'Prace wykraczające poza limit godzin w pakiecie abonamentowym rozliczane są według stawek:',
          '• Inżynier DevOps / Cloud Architect: 320 PLN netto za godzinę.',
          '• Specjalista ds. Cyberbezpieczeństwa (SOC / testy penetracyjne): 380 PLN netto za godzinę.',
          '• Programista Python / AI / wdrożenia RAG: 350 PLN netto za godzinę.',
          '• Prace realizowane w trybie pilnym poza standardowymi godzinami roboczymi (noc, weekendy, święta): obowiązuje mnożnik 1,5x stawki bazowej.',
        ].join('\n'),
        [
          '5. Rabaty handlowe i zniżki',
          '• Rabat przy płatności rocznej: Klienci wybierający płatność roczną z góry otrzymują stały rabat w wysokości 15% od cen katalogowych wszystkich pakietów abonamentowych (Starter, Business oraz Enterprise). Przykładowo dla pakietu Enterprise cena po 15% rabacie rocznym wynosi 12 665 PLN netto miesięcznie.',
          '• Rabat wieloletni: Podpisanie umowy na okres 24 miesięcy uprawnia dodatkowo do 5% zniżki na wszystkie projekty migracji do chmury oraz audyty bezpieczeństwa.',
          '• Program dla organizacji non-profit i uczelni: dodatkowy upust 10% po weryfikacji statusu.',
          '6. Warunki płatności, podatek VAT i fakturowanie',
          '• Podatek VAT: Wszystkie ceny wskazane w niniejszym cenniku są kwotami netto wyrażonymi w PLN. Do każdej pozycji doliczany jest podatek od towarów i usług VAT w wysokości 23%.',
          '• Termin płatności: Standardowy termin płatności faktur wynosi 14 dni kalendarzowych od daty wystawienia faktury VAT. Płatność realizowana jest przelewem bankowym na rachunek wskazany na fakturze.',
          '• Faktury abonamentowe wystawiane są z góry do 5. dnia roboczego każdego okresu rozliczeniowego i dostarczane w formie elektronicznej (e-faktura PDF oraz KSeF).',
          '7. Okres obowiązywania i wypowiedzenie umowy',
          'Umowy abonamentowe na czas nieokreślony można wypowiedzieć z zachowaniem 1-miesięcznego okresu wypowiedzenia ze skutkiem na koniec miesiąca kalendarzowego. Cennik obowiązuje od 1 stycznia 2026 r. do 31 grudnia 2026 r.',
        ].join('\n'),
      ],
    },
    {
      id: 'sample-regulamin-procedury-firmowe',
      filename: 'Regulamin_i_Procedury_Firmowe.pdf',
      size_bytes: 12173,
      is_sample: true,
      pages: [
        [
          'Regulamin i Procedury Firmowe 2026',
          'NovaCloud Solutions Sp. z o.o. | Polityka pracy zdalnej, bezpieczeństwa, rozliczeń i wsparcia',
          '1. Zasady pracy zdalnej i hybrydowej',
          'W firmie obowiązuje hybrydowy model organizacji pracy, łączący elastyczność pracy z domu z bezpośrednią współpracą zespołową w biurze:',
          '• Limit pracy zdalnej: Pracownicy mogą wykonywać pracę zdalną do 3 dni w tygodniu (domyślnie wtorek, środa i czwartek lub inne dni uzgodnione z bezpośrednim przełożonym). Minimum 2 dni w tygodniu realizowane są stacjonarnie w siedzibie firmy.',
          '• Okazjonalna praca zdalna: Niezależnie od modelu hybrydowego każdemu pracownikowi przysługuje do 24 dni okazjonalnej pracy zdalnej w roku kalendarzowym (zgodnie z Kodeksem pracy).',
          '• Godziny pracy i core hours: Obowiązuje elastyczny czas rozpoczęcia pracy między 7:30 a 10:00. Godziny rdzeniowe (core hours), w których zespół pozostaje dostępny na komunikatorze firmowym, to 10:00 – 15:00.',
          '• Wymagania techniczne pracy zdalnej: Stabilne łącze internetowe o przepustowości min. 50 Mb/s, obowiązkowe korzystanie z firmowego tunelu VPN, szyfrowany dysk laptopa (BitLocker / FileVault) oraz automatyczna blokada ekranu po 5 minutach bezczynności.',
        ].join('\n'),
        [
          '2. Bezpieczeństwo informacji i zgłaszanie incydentów',
          'Ochrona danych firmowych oraz danych klientów stanowi najwyższy priorytet operacyjny. Wszyscy pracownicy i współpracownicy zobowiązani są do przestrzegania poniższych reguł:',
          '• Zgłaszanie incydentów bezpieczeństwa: Każdy podejrzewany incydent bezpieczeństwa (np. próba phishingu, zgubienie lub kradzież laptopa albo telefonu służbowego, nieautoryzowane logowanie, podejrzenie wycieku danych lub infekcji złośliwym oprogramowaniem) należy zgłosić do zespołu Security/SOC niezwłocznie, nie później niż w ciągu 2 godzin od momentu jego wykrycia.',
          '• Kanały zgłaszania incydentów: e-mail alarmowy security@novacloud.example, całodobowy numer SOC 24/7 (+48 22 000 01 12) lub dedykowany formularz incydentów w intranecie.',
          '• Uwierzytelnianie i hasła: Na wszystkich kontach firmowych i chmurowych wymagane jest uwierzytelnianie wieloskładnikowe (MFA) oraz korzystanie z firmowego menedżera haseł. Obowiązuje bezwzględny zakaz zapisywania kluczy API, tokenów i haseł w repozytoriach kodu.',
          '• Klasyfikacja danych i RODO: Dane klasyfikuje się jako Publiczne, Wewnętrzne, Poufne lub Ściśle Tajne. W przypadku naruszenia ochrony danych osobowych Inspektor Ochrony Danych (IOD) dokonuje zgłoszenia do Prezesa UODO w maksymalnym terminie 72 godzin.',
        ].join('\n'),
        [
          '3. Fakturowanie, wydatki służbowe i zwrot kosztów',
          'Przejrzysty obieg dokumentów księgowych zapewnia terminowe rozliczanie dostawców oraz szybki zwrot wydatków poniesionych przez pracowników:',
          '• Faktury kosztowe i zakupowe: Wszystkie faktury od dostawców zewnętrznych muszą zostać przekazane do działu księgowości (faktury@novacloud.example) w ciągu 5 dni roboczych od daty otrzymania, wraz z opisem merytorycznym, numerem projektu i akceptacją kierownika.',
          '• Zwrot wydatków pracowniczych (reimbursement): Wnioski o zwrot wydatków służbowych (bilety kolejowe/lotnicze, hotele, paliwo, drobne zakupy biurowe do 500 PLN) należy złożyć w systemie HR do 10. dnia kolejnego miesiąca wraz ze skanami faktur imiennych lub paragonów.',
          '• Termin wypłaty zwrotu: Zatwierdzony zwrot kosztów pracowniczych jest przelewany na rachunek bankowy pracownika w ciągu 7 dni roboczych od akceptacji przez dział finansowy.',
          '• Limity podróży służbowych i delegacji: Nocleg w Polsce do 450 PLN brutto za dobę, nocleg zagraniczny do 180 EUR za dobę. Zakupy sprzętu IT powyżej 1 000 PLN netto wymagają wcześniejszej pisemnej zgody działu IT oraz dyrektora operacyjnego.',
        ].join('\n'),
        [
          '4. Wsparcie techniczne, gwarancja i onboarding',
          '• Godziny działania wsparcia technicznego (Service Desk / Helpdesk): Standardowe wsparcie techniczne działa od poniedziałku do piątku w godzinach 8:00 – 18:00 czasu polskiego (CET/CEST), z wyłączeniem dni ustawowo wolnych od pracy. Zgłoszenia przyjmowane są przez portal zgłoszeniowy oraz adres support@novacloud.example.',
          '• Dyżur awaryjny 24/7: Dla klientów posiadających aktywny pakiet Business lub Enterprise dostępna jest całodobowa linia awaryjna 24/7 przeznaczona wyłącznie dla krytycznych awarii produkcyjnych (priorytet P1).',
          '• Gwarancja na wdrożenia i oprogramowanie: Wszystkie wdrożenia chmurowe oraz dedykowane moduły oprogramowania objęte są 12-miesięczną gwarancją jakości liczoną od daty podpisania protokołu odbioru. Wady krytyczne w okresie gwarancji usuwane są w terminie do 48 godzin roboczych.',
          '5. Procedura wdrożenia nowego pracownika (Onboarding)',
          '• Dzień 1: Odbiór skonfigurowanego laptopa, aktywacja konta z MFA, obowiązkowe szkolenie BHP oraz szkolenie z bezpieczeństwa informacji i RODO.',
          '• Tydzień 1: Przypisanie opiekuna wdrożeniowego (Buddy), dostęp do repozytoriów i dokumentacji projektowej, pierwsze spotkanie z zespołem technicznym.',
          '• Dzień 30: Spotkanie podsumowujące onboarding z bezpośrednim menedżerem, ocena postępów oraz ustalenie celów rozwojowych na dalszą część okresu próbnego.',
        ].join('\n'),
      ],
    },
    {
      id: 'sample-polityka-bezpieczenstwa-i-rodo-2026',
      filename: 'Polityka_Bezpieczenstwa_i_RODO_2026.pdf',
      size_bytes: 10108,
      is_sample: true,
      pages: [
        [
          'Polityka Bezpieczeństwa Informacji i RODO 2026',
          'CloudCraft / NovaCloud Security Compliance | Dokument nr SEC-RODO-2026 | Obowiązuje od 01.01.2026',
          '1. Zasady przetwarzania danych osobowych (RODO)',
          'Organizacja przetwarza dane osobowe zgodnie z Rozporządzeniem Parlamentu Europejskiego i Rady (UE) 2016/679 (RODO), stosując zasady zgodności z prawem, przejrzystości, minimalizacji danych, ograniczenia celu, integralności, poufności oraz rozliczalności.',
          '• Inspektor Ochrony Danych (IOD): Wyznaczono Inspektora Ochrony Danych dostępnego pod adresem e-mail iod@cloudcraft.pl. Z IOD można kontaktować się we wszystkich sprawach dotyczących przetwarzania danych osobowych, ocen skutków DPIA oraz realizacji praw podmiotów danych.',
          '• Okres retencji dokumentacji finansowej i logów: Dokumentacja finansowo-księgowa, faktury oraz logi audytowe i systemowe przechowywane są przez okres 5 lat (licząc od końca roku kalendarzowego, w którym powstał obowiązek podatkowy lub zarejestrowano zdarzenie). Po upływie okresu retencji dane podlegają bezpiecznemu usunięciu lub trwałej anonimizacji.',
          '• Rejestr czynności i powierzenie danych: Rejestr Czynności Przetwarzania (RCP) oraz umowy powierzenia przetwarzania danych (DPA) z podwykonawcami chmurowymi są przeglądane co najmniej raz w roku przez IOD oraz dział prawny.',
        ].join('\n'),
        [
          '2. Standardy szyfrowania, MFA/2FA i kopie zapasowe',
          'Wszystkie zasoby informatyczne oraz dane klientów podlegają obowiązkowym środkom technicznym chroniącym poufność, integralność i dostępność informacji:',
          '• Szyfrowanie danych w spoczynku (data at rest): Wszystkie bazy danych, wolumeny dyskowe, magazyny obiektowe oraz kopie zapasowe są obowiązkowo szyfrowane standardem AES-256 z zarządzaniem kluczami w module KMS i automatyczną rotacją kluczy co 90 dni.',
          '• Szyfrowanie danych w tranzycie (data in transit): Cała komunikacja sieciowa (API REST, panel WWW, połączenia między usługami i bazami danych) jest szyfrowana protokołem TLS 1.3 z wymuszonym nagłówkiem HSTS oraz wyłączonymi starszymi wersjami TLS 1.0/1.1.',
          '• Obowiązkowe uwierzytelnianie dwuskładnikowe (MFA/2FA): Wszystkie konta pracowników, administratorów oraz dostępy do środowisk chmurowych i repozytoriów kodu wymagają aktywnego uwierzytelniania MFA/2FA (klucze sprzętowe FIDO2/WebAuthn lub aplikacje TOTP).',
          '• Automatyczne kopie zapasowe (backupy): System wykonuje automatyczne, szyfrowane backupy co 6 godzin z replikacją geograficzną w dwóch niezależnych regionach Unii Europejskiej (region podstawowy Warszawa / Frankfurt oraz zapasowy Dublin / Paryż). Comiesięczne testy odtwarzania (DR drill) weryfikują cele RPO <= 6 godzin i RTO <= 2 godziny.',
        ].join('\n'),
        [
          '3. Procedura naruszeń ochrony danych (UODO 72h)',
          '• Zgłaszanie naruszeń do Prezesa UODO: Każde stwierdzone naruszenie ochrony danych osobowych (data breach) skutkujące ryzykiem naruszenia praw lub wolności osób fizycznych podlega obowiązkowemu zgłoszeniu do Prezesa Urzędu Ochrony Danych Osobowych (UODO) w ciągu 72 godzin od momentu stwierdzenia naruszenia. Zgłoszenie koordynuje IOD (iod@cloudcraft.pl) wraz z zespołem bezpieczeństwa.',
          '• Informowanie osób dotkniętych naruszeniem: Jeżeli naruszenie wiąże się z wysokim ryzykiem dla praw lub wolności osób fizycznych, organizacja zawiadamia je bez zbędnej zwłoki prostym i jasnym językiem wraz z opisem podjętych środków zaradczych.',
          '4. Audyty bezpieczeństwa, pentesty i prawa podmiotów danych',
          '• Kwartalne audyty i testy penetracyjne: Infrastruktura chmurowa oraz aplikacje produkcyjne przechodzą kwartalne audyty bezpieczeństwa (co 3 miesiące) oraz niezależne testy penetracyjne (pentesty OWASP ASVS), uzupełnione o automatyczne skanowanie podatności SAST/DAST w CI/CD.',
          '• Realizacja praw podmiotów danych (RODO art. 15–22): Osoby, których dane są przetwarzane, mają prawo żądania dostępu do danych, ich sprostowania, usunięcia (prawo do bycia zapomnianym), ograniczenia przetwarzania oraz przenoszenia danych w ustrukturyzowanym formacie JSON/CSV.',
          '• Termin realizacji wniosków: Wszystkie wnioski dotyczące praw podmiotów danych (dostęp, usunięcie, przenoszenie) kierowane na adres iod@cloudcraft.pl są realizowane maksymalnie w ciągu 14 dni od daty otrzymania wniosku.',
        ].join('\n'),
      ],
    },
  ];

  /* ==========================================================================
     Polish Diacritic Folding, Stemming & Hybrid BM25 + TF-IDF Retriever
     ========================================================================== */

  const POLISH_FOLD_MAP = {
    'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
    'Ą': 'a', 'Ć': 'c', 'Ę': 'e', 'Ł': 'l', 'Ń': 'n', 'Ó': 'o', 'Ś': 's', 'Ź': 'z', 'Ż': 'z',
  };

  const STOPWORDS = new Set([
    'i', 'w', 'z', 'na', 'do', 'o', 'u', 'a', 'po', 'za', 'od', 'ze', 'we',
    'czy', 'jest', 'sa', 'jak', 'jaki', 'jaka', 'jakie', 'jakich', 'jakim',
    'ile', 'przy', 'dla', 'oraz', 'lub', 'albo', 'nie', 'sie', 'to', 'ten',
    'ta', 'te', 'tym', 'tego', 'tej', 'tych', 'przez', 'nad', 'pod', 'bez',
    'jako', 'co', 'gdzie', 'kiedy', 'kto', 'ma', 'maja', 'mozna', 'moze',
    'byc', 'byl', 'byla', 'byly', 'jego', 'jej', 'ich', 'nas', 'nam', 'tak',
    'tez', 'juz', 'tylko', 'ktory', 'ktora', 'ktore', 'ktorych', 'ktorym',
    'wszystkie', 'wszystkich', 'kazdy', 'kazda', 'kazde', 'zostac', 'zostal',
    'zostala', 'zostaly', 'bedzie', 'beda', 'bardzo', 'wiecej', 'mniej',
    'przysluguje', 'dotyczy', 'dziala', 'wynosi', 'wraz',
    'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'of', 'in',
    'to', 'for', 'and', 'or', 'an', 'on', 'at', 'with', 'from', 'by', 'as',
    'what', 'how', 'when', 'where', 'who', 'which', 'does', 'do', 'did',
    'can', 'could', 'should', 'would', 'have', 'has', 'had', 'this', 'that',
    'these', 'those', 'it', 'its', 'about', 'into', 'their', 'our', 'your',
  ]);

  const PL_SUFFIXES = [
    'owaniu', 'owanie', 'owania', 'owaniem', 'owych', 'owego', 'owemu', 'owymi',
    'owej', 'iami', 'kach', 'kami', 'aniu', 'anie', 'ania', 'enia', 'eniu', 'enie',
    'osci', 'osc', 'ach', 'ami', 'ego', 'emu', 'ych', 'ymi', 'owe', 'owa', 'owy',
    'nej', 'nym', 'nych', 'nego', 'nemu', 'ow', 'om', 'em', 'ej', 'ie', 'ia',
    'iu', 'ii', 'ki', 'ka', 'ke', 'ku', 'ch', 'cy', 'ce', 'ci', 'ne', 'na', 'ny',
    'a', 'e', 'i', 'o', 'u', 'y',
  ];

  const SYNONYM_GROUPS = [
    ['kosztuje', 'koszt', 'cena', 'cennik', 'oplata', 'abonament', 'stawka', 'price', 'cost'],
    ['rabat', 'znizka', 'upust', 'discount'],
    ['rocznej', 'rocznym', 'roczny', 'roczna', 'rok', 'annual', 'yearly'],
    ['platnosci', 'platnosc', 'rozliczeniu', 'rozliczenie', 'faktura', 'fakturowanie', 'payment', 'invoice'],
    ['zdalnej', 'zdalna', 'zdalnie', 'zdalny', 'remote'],
    ['wsparcie', 'wsparcia', 'helpdesk', 'support', 'service'],
    ['godzinach', 'godziny', 'godzin', 'hours'],
    ['incydent', 'incydentow', 'naruszenie', 'awaria', 'bezpieczenstwa', 'bezpieczenstwo', 'security'],
    ['zwrot', 'wydatkow', 'kosztow', 'reimbursement', 'delegacje'],
    ['gwarancja', 'gwarancji', 'warranty'],
    ['migracja', 'migracji', 'chmury', 'chmurowej', 'cloud'],
    ['reakcji', 'sla', 'dostepnosc'],
    ['szyfrowanie', 'szyfrowania', 'szyfrowane', 'aes-256', 'tls', 'encryption'],
    ['backup', 'backupy', 'backupow', 'kopie', 'kopii', 'zapasowe', 'zapasowych'],
    ['rodo', 'gdpr', 'uodo', 'iod'],
    ['retencji', 'retencja', 'przechowywania', 'przechowywane', 'retention'],
    ['pentesty', 'penetracyjne', 'penetracyjnych'],
  ];

  const SYNONYM_LOOKUP = Object.create(null);
  SYNONYM_GROUPS.forEach(function (group, idx) {
    const tag = 'syn_' + idx;
    group.forEach(function (term) {
      SYNONYM_LOOKUP[term] = tag;
    });
  });

  function foldPolish(text) {
    return String(text || '')
      .replace(/[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/g, function (ch) {
        return POLISH_FOLD_MAP[ch] || ch;
      })
      .toLowerCase();
  }

  function stemToken(token) {
    if (token.length <= 4 || (token[0] >= '0' && token[0] <= '9')) {
      return token;
    }
    for (let i = 0; i < PL_SUFFIXES.length; i += 1) {
      const suffix = PL_SUFFIXES[i];
      if (token.endsWith(suffix) && token.length - suffix.length >= 3) {
        return token.slice(0, token.length - suffix.length);
      }
    }
    return token;
  }

  function matchTokens(folded) {
    return folded.match(/[a-z0-9]+(?:[:./-][a-z0-9]+)?/g) || [];
  }

  function tokenizeTerms(text, includeSynonyms) {
    const rawTokens = matchTokens(foldPolish(text));
    const terms = [];
    for (let i = 0; i < rawTokens.length; i += 1) {
      const tok = rawTokens[i];
      if (tok.length < 2 && !/^\d+$/.test(tok)) continue;
      if (STOPWORDS.has(tok)) continue;

      const stemmed = stemToken(tok);
      if (STOPWORDS.has(stemmed)) continue;

      terms.push(stemmed);
      if (stemmed !== tok) terms.push(tok);

      if (includeSynonyms) {
        const synTag = SYNONYM_LOOKUP[tok] || SYNONYM_LOOKUP[stemmed];
        if (synTag) terms.push(synTag);
      }
    }
    return terms;
  }

  function tokenizeContentWords(text) {
    const rawTokens = matchTokens(foldPolish(text));
    const result = [];
    for (let i = 0; i < rawTokens.length; i += 1) {
      const tok = rawTokens[i];
      if (tok.length < 2 && !/^\d+$/.test(tok)) continue;
      if (STOPWORDS.has(tok)) continue;
      const stemmed = stemToken(tok);
      if (STOPWORDS.has(stemmed)) continue;
      result.push(stemmed);
    }
    return result;
  }

  function chunkPageText(text) {
    const cleaned = String(text || '').trim();
    if (!cleaned) return [];
    if (cleaned.length <= CHUNK_SIZE) return [cleaned];

    const chunks = [];
    let start = 0;
    while (start < cleaned.length) {
      let end = Math.min(cleaned.length, start + CHUNK_SIZE);
      if (end < cleaned.length) {
        const nlIdx = cleaned.lastIndexOf('\n', end);
        const spIdx = cleaned.lastIndexOf(' ', end);
        const cut = nlIdx > start + 240 ? nlIdx : spIdx > start + 240 ? spIdx : end;
        end = cut;
      }
      const slice = cleaned.slice(start, end).trim();
      if (slice) chunks.push(slice);
      if (end >= cleaned.length) break;
      start = Math.max(end - CHUNK_OVERLAP, start + 1);
    }
    return chunks;
  }

  function buildExcerpt(chunkText, queryStemSet, maxLen) {
    const limit = maxLen || 380;
    const cleaned = String(chunkText || '').trim();
    if (cleaned.length <= limit) return cleaned;

    const lines = cleaned
      .split('\n')
      .map(function (ln) {
        return ln.trim();
      })
      .filter(Boolean);

    if (!lines.length) {
      return cleaned.slice(0, limit - 1).trimEnd() + '…';
    }

    let bestHits = -1;
    let bestIdx = 0;
    lines.forEach(function (line, idx) {
      const stems = new Set(tokenizeContentWords(line));
      let hits = 0;
      stems.forEach(function (s) {
        if (queryStemSet.has(s)) hits += 1;
      });
      if (hits > bestHits) {
        bestHits = hits;
        bestIdx = idx;
      }
    });

    if (bestHits <= 0) {
      return cleaned.slice(0, limit - 1).trimEnd() + '…';
    }

    const selected = [lines[bestIdx]];
    let totalChars = lines[bestIdx].length;
    let left = bestIdx - 1;
    let right = bestIdx + 1;

    while ((left >= 0 || right < lines.length) && totalChars < limit) {
      let added = false;
      if (right < lines.length && totalChars + lines[right].length + 1 <= limit) {
        selected.push(lines[right]);
        totalChars += lines[right].length + 1;
        right += 1;
        added = true;
      }
      if (left >= 0 && totalChars + lines[left].length + 1 <= limit) {
        selected.unshift(lines[left]);
        totalChars += lines[left].length + 1;
        left -= 1;
        added = true;
      }
      if (!added) break;
    }

    const snippet = selected.join('\n');
    return snippet.length > limit ? snippet.slice(0, limit - 1).trimEnd() + '…' : snippet;
  }

  function searchChunks(question, chunks, documentIds, topK) {
    const k1 = 1.5;
    const b = 0.75;
    const minScore = 0.18;

    let candidates = chunks;
    if (Array.isArray(documentIds)) {
      const allowed = new Set(documentIds);
      candidates = chunks.filter(function (c) {
        return allowed.has(c.document_id);
      });
    }
    if (!candidates.length) return [];

    const queryTerms = tokenizeTerms(question, true);
    const queryStems = Array.from(new Set(tokenizeContentWords(question)));
    if (!queryTerms.length || !queryStems.length) return [];

    const queryStemSet = new Set(queryStems);
    const queryFolded = foldPolish(question);
    const queryBigrams = [];
    for (let i = 0; i < queryStems.length - 1; i += 1) {
      queryBigrams.push(queryStems[i] + ' ' + queryStems[i + 1]);
    }

    const docTermLists = [];
    const docCounters = [];
    const docStemSets = [];
    const docSynSets = [];
    const df = Object.create(null);

    candidates.forEach(function (chunk) {
      const terms = tokenizeTerms(chunk.text, true);
      const counter = Object.create(null);
      const synSet = new Set();
      terms.forEach(function (t) {
        counter[t] = (counter[t] || 0) + 1;
        if (t.startsWith('syn_')) synSet.add(t);
      });
      Object.keys(counter).forEach(function (uniqueTerm) {
        df[uniqueTerm] = (df[uniqueTerm] || 0) + 1;
      });
      docTermLists.push(terms);
      docCounters.push(counter);
      docStemSets.push(new Set(tokenizeContentWords(chunk.text)));
      docSynSets.push(synSet);
    });

    const numDocs = candidates.length;
    const totalLen = docTermLists.reduce(function (acc, list) {
      return acc + list.length;
    }, 0);
    const avgDl = totalLen / Math.max(1, numDocs);

    const idf = Object.create(null);
    Object.keys(df).forEach(function (term) {
      const docFreq = df[term];
      idf[term] = Math.log((numDocs - docFreq + 0.5) / (docFreq + 0.5) + 1.0);
    });

    const queryTf = Object.create(null);
    queryTerms.forEach(function (t) {
      queryTf[t] = (queryTf[t] || 0) + 1;
    });

    const queryVec = Object.create(null);
    let qNormSq = 0;
    Object.keys(queryTf).forEach(function (term) {
      const termIdf = idf[term] !== undefined ? idf[term] : Math.log(numDocs + 1.5);
      const val = (1.0 + Math.log(queryTf[term])) * termIdf;
      queryVec[term] = val;
      qNormSq += val * val;
    });
    const queryNorm = Math.sqrt(qNormSq) || 1.0;

    const querySyns = new Set(
      queryTerms.filter(function (t) {
        return t.startsWith('syn_');
      })
    );

    const hits = [];

    candidates.forEach(function (chunk, idx) {
      const dCounter = docCounters[idx];
      const dLen = docTermLists[idx].length;
      if (dLen === 0) return;

      let directCount = 0;
      queryStemSet.forEach(function (s) {
        if (docStemSets[idx].has(s)) directCount += 1;
      });

      let synCount = 0;
      querySyns.forEach(function (s) {
        if (docSynSets[idx].has(s)) synCount += 1;
      });

      if (directCount === 0 && synCount < 2) return;

      // 1. BM25
      let bm25 = 0.0;
      Object.keys(queryTf).forEach(function (term) {
        const tf = dCounter[term] || 0;
        if (tf === 0) return;
        const termIdf = idf[term] || 0.0;
        const weight = term.startsWith('syn_') ? 0.55 : 1.0;
        const denom = tf + k1 * (1.0 - b + b * (dLen / Math.max(1.0, avgDl)));
        bm25 += weight * termIdf * ((tf * (k1 + 1.0)) / denom);
      });
      const bm25Norm = bm25 > 0 ? bm25 / (bm25 + 2.5) : 0.0;

      // 2. TF-IDF cosine
      let dot = 0.0;
      let docNormSq = 0.0;
      Object.keys(dCounter).forEach(function (term) {
        const val = (1.0 + Math.log(dCounter[term])) * (idf[term] || 0.0);
        docNormSq += val * val;
        if (queryVec[term] !== undefined) {
          dot += val * queryVec[term];
        }
      });
      const cosine = dot / (queryNorm * (Math.sqrt(docNormSq) || 1.0));

      // 3. Query coverage
      const effectiveMatched = directCount + 0.5 * synCount;
      const coverage = Math.min(1.0, effectiveMatched / Math.max(1, queryStemSet.size));

      // 4. Phrase / bigram bonus
      const chunkFolded = foldPolish(chunk.text);
      let phraseBonus = 0.0;
      if (queryFolded.length >= 6 && chunkFolded.indexOf(queryFolded) !== -1) {
        phraseBonus = 0.12;
      } else if (queryBigrams.length) {
        const chunkStemSeq = tokenizeContentWords(chunk.text).join(' ');
        if (
          queryBigrams.some(function (bg) {
            return chunkStemSeq.indexOf(bg) !== -1;
          })
        ) {
          phraseBonus = 0.07;
        }
      }

      let combined = 0.48 * bm25Norm + 0.28 * cosine + 0.24 * coverage + phraseBonus;
      combined = Math.min(0.99, Math.max(0.0, combined));

      if (queryStemSet.size >= 3 && directCount === 1 && synCount === 0 && combined < 0.35) {
        return;
      }

      if (combined >= minScore) {
        hits.push({
          chunk: chunk,
          score: Number(combined.toFixed(4)),
          excerpt: buildExcerpt(chunk.text, queryStemSet, 380),
        });
      }
    });

    hits.sort(function (a, c) {
      if (c.score !== a.score) return c.score - a.score;
      if (a.chunk.page_number !== c.chunk.page_number) {
        return a.chunk.page_number - c.chunk.page_number;
      }
      return a.chunk.chunk_index - c.chunk.chunk_index;
    });

    return hits.slice(0, Math.max(1, topK || 4));
  }

  /* ==========================================================================
     Grounded Polish Extractive Synthesizer (Demo Mode)
     ========================================================================== */

  function synthesizeGroundedAnswer(question, hits) {
    if (!hits.length) {
      return {
        answer:
          'Nie znalazłem odpowiedzi na to pytanie w wybranych dokumentach PDF. ' +
          'Spróbuj przeformułować zapytanie, rozszerzyć zakres dokumentów w panelu bocznym lub wgrać odpowiedni plik PDF.',
        found_in_documents: false,
      };
    }

    const queryStemSet = new Set(tokenizeContentWords(question));
    const seenLines = new Set();
    const bulletPoints = [];

    hits.forEach(function (hit) {
      const citationTag = '[' + hit.chunk.filename + ', str. ' + hit.chunk.page_number + ']';
      const rawLines = hit.excerpt
        .split('\n')
        .map(function (ln) {
          return ln.replace(/^[•\-*]\s*/, '').trim();
        })
        .filter(function (ln) {
          return ln.length >= 18;
        });

      const scoredLines = rawLines
        .map(function (ln, idx) {
          const stems = new Set(tokenizeContentWords(ln));
          let overlap = 0;
          stems.forEach(function (s) {
            if (queryStemSet.has(s)) overlap += 1;
          });
          return { line: ln, overlap: overlap, idx: idx };
        })
        .sort(function (a, b) {
          if (b.overlap !== a.overlap) return b.overlap - a.overlap;
          return a.idx - b.idx;
        });

      const picked = scoredLines.slice(0, 2);
      if (!picked.length && hit.excerpt.trim()) {
        picked.push({ line: hit.excerpt.trim(), overlap: 1, idx: 0 });
      }

      picked.forEach(function (item) {
        const key = foldPolish(item.line).slice(0, 90);
        if (seenLines.has(key) || bulletPoints.length >= 4) return;
        seenLines.add(key);
        bulletPoints.push('- ' + item.line + ' ' + citationTag);
      });
    });

    const primaryHit = hits[0];
    const intro =
      'Na podstawie przeszukanej dokumentacji (główne źródło: [' +
      primaryHit.chunk.filename +
      ', str. ' +
      primaryHit.chunk.page_number +
      ']):';

    return {
      answer: intro + '\n\n' + bulletPoints.join('\n'),
      found_in_documents: true,
    };
  }

  /* ==========================================================================
     Client-Side Sliding-Window Rate Limiter (10/min, 100/day)
     ========================================================================== */

  const minuteTimestamps = [];
  const dayTimestamps = [];

  function pruneWindows(nowMs) {
    while (minuteTimestamps.length && nowMs - minuteTimestamps[0] >= 60000) {
      minuteTimestamps.shift();
    }
    while (dayTimestamps.length && nowMs - dayTimestamps[0] >= 86400000) {
      dayTimestamps.shift();
    }
  }

  function peekRateLimit() {
    const nowMs = Date.now();
    pruneWindows(nowMs);
    const remMin = Math.max(0, LIMIT_PER_MINUTE - minuteTimestamps.length);
    const remDay = Math.max(0, LIMIT_PER_DAY - dayTimestamps.length);
    let resetSec = 60;
    if (minuteTimestamps.length > 0) {
      resetSec = Math.max(1, Math.ceil((minuteTimestamps[0] + 60000 - nowMs) / 1000));
    }
    return {
      limit_per_minute: LIMIT_PER_MINUTE,
      remaining_minute: remMin,
      limit_per_day: LIMIT_PER_DAY,
      remaining_day: remDay,
      reset_seconds: resetSec,
    };
  }

  function consumeRateLimit() {
    const nowMs = Date.now();
    pruneWindows(nowMs);

    if (minuteTimestamps.length >= LIMIT_PER_MINUTE) {
      const retrySec = Math.max(1, Math.ceil((minuteTimestamps[0] + 60000 - nowMs) / 1000));
      return {
        allowed: false,
        retryAfter: retrySec,
        rateLimit: peekRateLimit(),
        detail:
          'Przekroczono limit ' +
          LIMIT_PER_MINUTE +
          ' zapytań na minutę (ochrona Rate Limiting aktywna). Spróbuj ponownie za ' +
          retrySec +
          ' s.',
      };
    }

    if (dayTimestamps.length >= LIMIT_PER_DAY) {
      const retrySec = Math.max(1, Math.ceil((dayTimestamps[0] + 86400000 - nowMs) / 1000));
      return {
        allowed: false,
        retryAfter: retrySec,
        rateLimit: peekRateLimit(),
        detail:
          'Przekroczono dzienny limit ' +
          LIMIT_PER_DAY +
          ' zapytań w sesji demonstracyjnej.',
      };
    }

    minuteTimestamps.push(nowMs);
    dayTimestamps.push(nowMs);
    return {
      allowed: true,
      retryAfter: 0,
      rateLimit: peekRateLimit(),
      detail: '',
    };
  }

  /* ==========================================================================
     Client-Side PDF Text Extraction (Uncompressed + DecompressionStream Flate)
     ========================================================================== */

  const CP1250_DECODE = {
    0x80: '€', 0x84: '„', 0x8c: 'Ś', 0x8f: 'Ź', 0x94: '”', 0x95: '•',
    0x96: '–', 0x97: '—', 0x9c: 'ś', 0x9f: 'ź', 0xa3: 'Ł', 0xa5: 'Ą',
    0xa7: '§', 0xaf: 'Ż', 0xb3: 'ł', 0xb9: 'ą', 0xbf: 'ż', 0xc6: 'Ć',
    0xca: 'Ę', 0xd1: 'Ń', 0xd3: 'Ó', 0xe6: 'ć', 0xea: 'ę', 0xf1: 'ń', 0xf3: 'ó',
  };

  function decodePdfByte(code) {
    if (CP1250_DECODE[code]) return CP1250_DECODE[code];
    if (code >= 0x20 && code <= 0x7e) return String.fromCharCode(code);
    if (code >= 0xa0 && code <= 0xff) return String.fromCharCode(code);
    if (code === 0x09 || code === 0x0a || code === 0x0d) return ' ';
    return '';
  }

  function decodePdfLiteralString(raw) {
    let out = '';
    for (let i = 0; i < raw.length; i += 1) {
      const ch = raw[i];
      if (ch === '\\' && i + 1 < raw.length) {
        const next = raw[i + 1];
        if (next >= '0' && next <= '7') {
          let oct = next;
          let j = i + 2;
          while (j < raw.length && oct.length < 3 && raw[j] >= '0' && raw[j] <= '7') {
            oct += raw[j];
            j += 1;
          }
          out += decodePdfByte(parseInt(oct, 8));
          i = j - 1;
        } else if (next === 'n') {
          out += '\n';
          i += 1;
        } else if (next === 'r') {
          out += '\n';
          i += 1;
        } else if (next === 't') {
          out += ' ';
          i += 1;
        } else if (next === '(' || next === ')' || next === '\\') {
          out += next;
          i += 1;
        } else {
          i += 1;
        }
      } else {
        out += decodePdfByte(raw.charCodeAt(i) & 0xff);
      }
    }
    return out;
  }

  function extractTextFromContentStream(streamText) {
    if (!streamText || streamText.indexOf('Tj') === -1 && streamText.indexOf('TJ') === -1) {
      return '';
    }
    const lines = [];
    // Parse (...) Tj and [ (...) ... ] TJ tokens
    const regex = /\((?:\\.|[^\\()])*\)\s*Tj|\[((?:\\.|[^\]])*?)\]\s*TJ/g;
    let match;
    while ((match = regex.exec(streamText)) !== null) {
      if (match[1] !== undefined) {
        const inner = match[1];
        const parts = [];
        const litRe = /\(((?:\\.|[^\\()])*)\)/g;
        let m2;
        while ((m2 = litRe.exec(inner)) !== null) {
          parts.push(decodePdfLiteralString(m2[1]));
        }
        const joined = parts.join('').trim();
        if (joined) lines.push(joined);
      } else {
        const rawLit = match[0].replace(/\)\s*Tj$/, '').slice(1);
        const decoded = decodePdfLiteralString(rawLit).trim();
        if (decoded) lines.push(decoded);
      }
    }
    return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim();
  }

  async function tryInflateBytes(compressedBytes) {
    if (typeof DecompressionStream === 'undefined') return null;
    const formats = ['deflate', 'deflate-raw'];
    for (let f = 0; f < formats.length; f += 1) {
      try {
        const ds = new DecompressionStream(formats[f]);
        const writer = ds.writable.getWriter();
        writer.write(compressedBytes);
        writer.close();
        const response = new Response(ds.readable);
        const buf = await response.arrayBuffer();
        return new Uint8Array(buf);
      } catch (_err) {
        // Try next deflate format
      }
    }
    return null;
  }

  function bytesToLatin1(bytes) {
    let out = '';
    const chunkLen = 8192;
    for (let i = 0; i < bytes.length; i += chunkLen) {
      const sub = bytes.subarray(i, Math.min(bytes.length, i + chunkLen));
      out += String.fromCharCode.apply(null, sub);
    }
    return out;
  }

  async function extractPdfPagesInBrowser(arrayBuffer) {
    const bytes = new Uint8Array(arrayBuffer);
    const latin1 = bytesToLatin1(bytes);

    if (!latin1.startsWith('%PDF-')) {
      throw new Error('Plik nie ma prawidłowego nagłówka PDF (%PDF-).');
    }

    const pages = [];
    const streamRegex = /<<([\s\S]*?)>>\s*stream\r?\n([\s\S]*?)endstream/g;
    let match;

    while ((match = streamRegex.exec(latin1)) !== null) {
      const dict = match[1];
      const rawBody = match[2];

      // Skip ToUnicode / CMap or image streams
      if (/\/Subtype\s*\/Image/.test(dict) || rawBody.indexOf('begincmap') !== -1) {
        continue;
      }

      let streamText = rawBody;
      if (/\/Filter\s*(?:\[\s*)?\/FlateDecode/.test(dict)) {
        const bodyBytes = new Uint8Array(rawBody.length);
        for (let i = 0; i < rawBody.length; i += 1) {
          bodyBytes[i] = rawBody.charCodeAt(i) & 0xff;
        }
        const inflated = await tryInflateBytes(bodyBytes);
        if (!inflated) continue;
        streamText = bytesToLatin1(inflated);
        if (streamText.indexOf('begincmap') !== -1) continue;
      }

      const extracted = extractTextFromContentStream(streamText);
      if (extracted && extracted.length >= 12) {
        pages.push(extracted);
      }
    }

    if (!pages.length) {
      throw new Error(
        'Nie udało się wyodrębnić warstwy tekstowej z tego PDF w trybie przeglądarkowym ' +
          '(plik może być skanem, zaszyfrowany lub używać niestandardowego kodowania fontów). ' +
          'Dla pełnego parsowania pypdf uruchom backend FastAPI (Docker / Render / Hugging Face Spaces).'
      );
    }

    return pages;
  }

  /* ==========================================================================
     In-Memory Document Store & Request Router
     ========================================================================== */

  const store = {
    documents: [],
    chunks: [],
    pagesByDocId: Object.create(null),
    initialized: false,
  };

  function indexDocument(docSpec) {
    const docId = docSpec.id;
    const filename = docSpec.filename;
    const pages = docSpec.pages;
    const docChunks = [];

    pages.forEach(function (pageText, pageIdx) {
      const pageNumber = pageIdx + 1;
      const parts = chunkPageText(pageText);
      parts.forEach(function (partText, chunkIdx) {
        docChunks.push({
          document_id: docId,
          filename: filename,
          page_number: pageNumber,
          chunk_index: chunkIdx,
          text: partText,
        });
      });
    });

    const docInfo = {
      id: docId,
      filename: filename,
      page_count: pages.length,
      chunk_count: docChunks.length,
      size_bytes: docSpec.size_bytes || 0,
      is_sample: Boolean(docSpec.is_sample),
      uploaded_at: new Date().toISOString(),
    };

    store.documents.push(docInfo);
    store.pagesByDocId[docId] = pages.slice();
    docChunks.forEach(function (c) {
      store.chunks.push(c);
    });
    return docInfo;
  }

  function loadSamplesIntoStore() {
    let loadedCount = 0;
    const existingIds = new Set(
      store.documents.map(function (d) {
        return d.id;
      })
    );
    SAMPLE_DOCUMENTS.forEach(function (sample) {
      if (!existingIds.has(sample.id)) {
        indexDocument(sample);
        loadedCount += 1;
      }
    });
    return loadedCount;
  }

  function ensureInitialized() {
    if (!store.initialized) {
      store.initialized = true;
      loadSamplesIntoStore();
    }
  }

  function makeResponse(status, payload, extraHeaders) {
    const headerMap = Object.create(null);
    if (extraHeaders) {
      Object.keys(extraHeaders).forEach(function (k) {
        headerMap[k.toLowerCase()] = String(extraHeaders[k]);
      });
    }
    return {
      ok: status >= 200 && status < 300,
      status: status,
      headers: {
        get: function (name) {
          return headerMap[String(name || '').toLowerCase()] || null;
        },
      },
      json: async function () {
        return payload;
      },
    };
  }

  /* ==========================================================================
     v1.2.0: Confidence Calibration, Contextual Follow-Ups & Phrase Search
     ========================================================================== */

  function computeConfidence(question, hits) {
    if (!hits || !hits.length) {
      return { score: 0.0, level: 'none' };
    }
    const topScore = Math.max(0, Math.min(1, Number(hits[0].score) || 0));
    const queryStems = Array.from(new Set(tokenizeContentWords(question)));
    const combinedText = hits
      .map(function (h) {
        return (h.chunk && h.chunk.text) || h.excerpt || '';
      })
      .join('\n');
    const hitStems = new Set(tokenizeContentWords(combinedText));

    let covered = 0;
    queryStems.forEach(function (s) {
      if (hitStems.has(s)) covered += 1;
    });
    const coverage = queryStems.length > 0 ? covered / queryStems.length : topScore;
    const multiSupport = hits.length >= 2 ? 1.0 : 0.55;

    const raw = Math.max(0, Math.min(0.99, 0.55 * topScore + 0.30 * coverage + 0.15 * multiSupport));
    const score = Number(raw.toFixed(2));
    const level = score >= 0.72 ? 'high' : score >= 0.45 ? 'medium' : 'low';
    return { score: score, level: level };
  }

  function generateFollowupQuestions(question, hits) {
    const qFold = foldPolish(question);
    const qStems = new Set(tokenizeContentWords(question));

    function isTooSimilar(candidate) {
      const candFold = foldPolish(candidate);
      if (candFold === qFold) return true;
      const candStems = tokenizeContentWords(candidate);
      if (!candStems.length || !qStems.size) return false;
      let shared = 0;
      candStems.forEach(function (s) {
        if (qStems.has(s)) shared += 1;
      });
      return shared / Math.max(1, candStems.length) >= 0.62;
    }

    const candidates = [];
    const orderedCitedFiles = [];
    (hits || []).forEach(function (h) {
      const fname = (h.chunk && h.chunk.filename) || '';
      if (fname && orderedCitedFiles.indexOf(fname) === -1) {
        orderedCitedFiles.push(fname);
      }
    });

    if (!hits || !hits.length) {
      candidates.push(
        'Ile kosztuje pakiet Enterprise i jaki ma SLA?',
        'Jakie standardy szyfrowania obowiązują i w jakim czasie zgłasza się naruszenie RODO do UODO?',
        'Jakie są zasady pracy zdalnej i zgłaszania incydentów bezpieczeństwa?'
      );
    } else {
      orderedCitedFiles.forEach(function (fname) {
        if (fname === 'Cennik_Uslug_IT_2026.pdf') {
          candidates.push(
            'Czy przysługuje rabat przy płatności rocznej lub umowie 24-miesięcznej?',
            'Ile kosztuje migracja do chmury i audyt gotowości chmurowej?',
            'Jaki jest termin płatności faktur i stawka podatku VAT?',
            'Jakie są stawki godzinowe za prace dodatkowe poza pakietem?'
          );
        } else if (fname === 'Regulamin_i_Procedury_Firmowe.pdf') {
          candidates.push(
            'Jakie są zasady pracy zdalnej i godziny rdzeniowe (core hours)?',
            'W jakim czasie i jakimi kanałami zgłasza się incydent bezpieczeństwa?',
            'Jak wygląda procedura zwrotu wydatków służbowych i limity delegacji?',
            'W jakich godzinach działa wsparcie techniczne i ile trwa gwarancja?'
          );
        } else if (fname === 'Polityka_Bezpieczenstwa_i_RODO_2026.pdf') {
          candidates.push(
            'Jak często wykonywane są automatyczne kopie zapasowe (backupy) i w jakich regionach UE?',
            'Jaki jest adres e-mail Inspektora Ochrony Danych (IOD) i okres retencji logów?',
            'W jakim terminie realizowane są wnioski RODO o dostęp lub usunięcie danych?',
            'Jak często przeprowadzane są audyty bezpieczeństwa i testy penetracyjne?'
          );
        } else if (fname) {
          candidates.push(
            'Jakie są najważniejsze wymagania lub terminy w dokumencie ' + fname + '?',
            'Podsumuj kluczowe postanowienia dokumentu ' + fname + '.'
          );
        }
      });
    }

    const picked = [];
    const seen = new Set();
    for (let i = 0; i < candidates.length && picked.length < 3; i += 1) {
      const c = candidates[i];
      if (!seen.has(c) && !isTooSimilar(c)) {
        seen.add(c);
        picked.push(c);
      }
    }
    return picked;
  }

  function buildCenteredSnippet(pageText, firstMatchIdx, matchLen, maxLen) {
    const targetLen = maxLen || 180;
    const flat = String(pageText || '').replace(/\s+/g, ' ').trim();
    if (flat.length <= targetLen) return flat;

    const half = Math.floor((targetLen - matchLen) / 2);
    let start = Math.max(0, firstMatchIdx - half);
    let end = Math.min(flat.length, start + targetLen);
    if (end - start < targetLen) {
      start = Math.max(0, end - targetLen);
    }

    if (start > 0) {
      const nextSpace = flat.indexOf(' ', start);
      if (nextSpace !== -1 && nextSpace < firstMatchIdx) {
        start = nextSpace + 1;
      }
    }
    if (end < flat.length) {
      const prevSpace = flat.lastIndexOf(' ', end);
      if (prevSpace > firstMatchIdx + matchLen) {
        end = prevSpace;
      }
    }

    const prefix = start > 0 ? '...' : '';
    const suffix = end < flat.length ? '...' : '';
    return prefix + flat.slice(start, end).trim() + suffix;
  }

  function searchPhraseAcrossPages(query, documentIds, limit) {
    const foldedQuery = foldPolish(query).trim();
    if (foldedQuery.length < 2) {
      return { totalMatches: 0, results: [] };
    }

    const allowedIds = Array.isArray(documentIds) ? new Set(documentIds) : null;
    const hits = [];
    let totalMatches = 0;

    store.documents.forEach(function (doc) {
      if (allowedIds && !allowedIds.has(doc.id)) return;
      const pages = store.pagesByDocId[doc.id] || [];
      pages.forEach(function (pageText, pageIdx) {
        const flatPage = String(pageText || '').replace(/\s+/g, ' ').trim();
        const foldedPage = foldPolish(flatPage);
        let count = 0;
        let firstIdx = -1;
        let cursor = 0;
        let foundIdx = foldedPage.indexOf(foldedQuery, cursor);

        while (foundIdx !== -1) {
          if (firstIdx === -1) firstIdx = foundIdx;
          count += 1;
          cursor = foundIdx + foldedQuery.length;
          foundIdx = foldedPage.indexOf(foldedQuery, cursor);
        }

        if (count > 0) {
          totalMatches += count;
          hits.push({
            document_id: doc.id,
            filename: doc.filename,
            page_number: pageIdx + 1,
            match_count: count,
            snippet: buildCenteredSnippet(flatPage, firstIdx, foldedQuery.length, 180),
          });
        }
      });
    });

    hits.sort(function (a, b) {
      if (b.match_count !== a.match_count) return b.match_count - a.match_count;
      if (a.filename !== b.filename) return a.filename.localeCompare(b.filename);
      return a.page_number - b.page_number;
    });

    const maxResults = Math.max(1, Math.min(50, parseInt(limit, 10) || 20));
    return {
      totalMatches: totalMatches,
      results: hits.slice(0, maxResults),
    };
  }

  /* ==========================================================================
     v1.2.0: In-Memory Session Analytics (zero PII, zero API keys stored)
     ========================================================================== */

  const analytics = {
    startedAtMs: Date.now(),
    totalQueries: 0,
    groundedQueries: 0,
    ungroundedQueries: 0,
    rateLimitedRequests: 0,
    searchQueries: 0,
    totalLatencyMs: 0.0,
    citationsByDoc: Object.create(null),
  };

  function recordAskAnalytics(found, latencyMs, citations) {
    analytics.totalQueries += 1;
    if (found) {
      analytics.groundedQueries += 1;
    } else {
      analytics.ungroundedQueries += 1;
    }
    analytics.totalLatencyMs += Number(latencyMs) || 0;
    (citations || []).forEach(function (cit) {
      if (cit && cit.filename) {
        analytics.citationsByDoc[cit.filename] =
          (analytics.citationsByDoc[cit.filename] || 0) + 1;
      }
    });
  }

  function snapshotAnalytics() {
    const groundingRate =
      analytics.totalQueries > 0
        ? Number(((analytics.groundedQueries / analytics.totalQueries) * 100).toFixed(1))
        : 0.0;
    const avgLatency =
      analytics.totalQueries > 0
        ? Number((analytics.totalLatencyMs / analytics.totalQueries).toFixed(1))
        : 0.0;

    const topCited = Object.keys(analytics.citationsByDoc)
      .map(function (fname) {
        return {
          filename: fname,
          citations_count: analytics.citationsByDoc[fname],
        };
      })
      .sort(function (a, b) {
        if (b.citations_count !== a.citations_count) {
          return b.citations_count - a.citations_count;
        }
        return a.filename.localeCompare(b.filename);
      });

    return {
      total_queries: analytics.totalQueries,
      grounded_queries: analytics.groundedQueries,
      ungrounded_queries: analytics.ungroundedQueries,
      grounding_rate_pct: groundingRate,
      rate_limited_requests: analytics.rateLimitedRequests,
      search_queries: analytics.searchQueries,
      avg_latency_ms: avgLatency,
      top_cited_documents: topCited,
      uptime_seconds: Math.max(0, Math.floor((Date.now() - analytics.startedAtMs) / 1000)),
    };
  }

  function nowMsPerf() {
    return typeof performance !== 'undefined' && typeof performance.now === 'function'
      ? performance.now()
      : Date.now();
  }

  /* ==========================================================================
     v1.3.0: Structured PDF Summary & Cross-Document Comparison
     ========================================================================== */

  const FACT_PATTERNS = [
    {
      category: 'kwota',
      regex: /\b\d{1,3}(?:[ \u00a0]\d{3})*(?:[.,]\d{1,2})?\s*(?:PLN|EUR|USD)(?:\s*(?:netto|brutto))?(?:\s*\/\s*(?:mies\.|miesiąc|h|godz\.|dobę))?/gi,
    },
    {
      category: 'procent',
      regex: /\b\d{1,3}(?:[.,]\d{1,2})?\s*%/g,
    },
    {
      category: 'termin',
      regex: /\b(?:co\s+\d+\s+(?:godzin|godziny|miesięcy|miesiące|dni)|(?:do\s+|w\s+ciągu\s+)?\d+\s+(?:minut|minuty|godzin|godziny|dni(?:\s+(?:roboczych|kalendarzowych))?|miesięcy|miesiące|lat|lata|tyg(?:odni)?)|(?:\d{1,2}:\d{2}\s*[–-]\s*\d{1,2}:\d{2}))\b/gi,
    },
    {
      category: 'kontakt',
      regex: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g,
    },
    {
      category: 'standard',
      regex: /\b(?:AES-256|TLS\s*1\.3|RODO|GDPR|UODO|MFA\/2FA|MFA|2FA|ISO\s*27001|OWASP\s*ASVS|SLA|KSeF|VPN|BitLocker|FileVault|SOC\s*24\/7|SAST\/DAST)\b/g,
    },
  ];

  function isBoilerplateLine(line) {
    const trimmed = String(line || '').trim();
    if (trimmed.length < 28) return true;
    if (/^Strona\s+\d+\s+z\s+\d+/i.test(trimmed)) return true;
    if (/Dokument ofertowy nr|Dokument nr\s+SEC-|Obowiązuje od\s+\d/i.test(trimmed)) return true;
    return false;
  }

  function extractDocumentHighlights(pages) {
    const highlights = [];
    const maxTotal = 8;

    pages.forEach(function (pageText, idx) {
      if (highlights.length >= maxTotal) return;
      const pageNumber = idx + 1;
      const lines = String(pageText || '')
        .split(/\r?\n/)
        .map(function (ln) {
          return ln.replace(/^[•\-*]\s*/, '').trim();
        })
        .filter(function (ln) {
          return !isBoilerplateLine(ln);
        });

      const scored = lines
        .map(function (ln, lineIdx) {
          let signal = 0;
          if (/\d/.test(ln)) signal += 2;
          if (/:/.test(ln)) signal += 2;
          if (/PLN|EUR|%|SLA|RODO|UODO|AES-256|TLS|godz|dni|lat/i.test(ln)) signal += 2;
          if (ln.length >= 65 && ln.length <= 280) signal += 1;
          return { text: ln, signal: signal, lineIdx: lineIdx };
        })
        .sort(function (a, b) {
          if (b.signal !== a.signal) return b.signal - a.signal;
          return a.lineIdx - b.lineIdx;
        });

      const perPageCap = pages.length <= 3 ? 2 : 2;
      let taken = 0;
      for (let i = 0; i < scored.length && taken < perPageCap && highlights.length < maxTotal; i += 1) {
        let snippet = scored[i].text;
        if (snippet.length > 220) {
          const cut = snippet.lastIndexOf(' ', 216);
          snippet = snippet.slice(0, cut > 120 ? cut : 216).trimEnd() + '…';
        }
        highlights.push({
          page_number: pageNumber,
          text: snippet,
        });
        taken += 1;
      }
    });

    return highlights;
  }

  function extractDocumentFacts(pages) {
    const byCategory = {
      kwota: [],
      procent: [],
      termin: [],
      kontakt: [],
      standard: [],
    };
    const seen = new Set();

    pages.forEach(function (pageText, idx) {
      const pageNumber = idx + 1;
      const text = String(pageText || '');

      FACT_PATTERNS.forEach(function (spec) {
        const re = new RegExp(spec.regex.source, spec.regex.flags);
        let match;
        while ((match = re.exec(text)) !== null) {
          const val = String(match[0]).replace(/\s+/g, ' ').trim();
          if (!val) continue;
          const dedupKey = spec.category + ':' + foldPolish(val);
          if (seen.has(dedupKey)) continue;
          seen.add(dedupKey);
          byCategory[spec.category].push({
            category: spec.category,
            value: val,
            page_number: pageNumber,
          });
        }
      });
    });

    // Interleave categories round-robin so all detected fact types appear within max 12 items
    const ordered = [];
    const cats = ['kwota', 'procent', 'termin', 'standard', 'kontakt'];
    let added = true;
    let round = 0;
    while (ordered.length < 12 && added) {
      added = false;
      for (let i = 0; i < cats.length && ordered.length < 12; i += 1) {
        const bucket = byCategory[cats[i]];
        if (round < bucket.length) {
          ordered.push(bucket[round]);
          added = true;
        }
      }
      round += 1;
    }

    return ordered;
  }

  function buildDocStarterQuestions(docInfo) {
    const fname = (docInfo && docInfo.filename) || '';
    if (fname === 'Cennik_Uslug_IT_2026.pdf') {
      return [
        'Ile kosztuje pakiet Enterprise i jaki ma gwarantowany czas reakcji SLA?',
        'Czy przysługuje rabat przy płatności rocznej lub umowie 24-miesięcznej?',
        'Jakie są koszty migracji do chmury oraz termin płatności faktur?',
      ];
    }
    if (fname === 'Regulamin_i_Procedury_Firmowe.pdf') {
      return [
        'Jakie są zasady pracy zdalnej i godziny rdzeniowe (core hours)?',
        'W jakim czasie i jakimi kanałami zgłasza się incydent bezpieczeństwa?',
        'W jakich godzinach działa wsparcie techniczne i jak rozlicza się wydatki służbowe?',
      ];
    }
    if (fname === 'Polityka_Bezpieczenstwa_i_RODO_2026.pdf') {
      return [
        'Jakie standardy szyfrowania obowiązują i w jakim czasie zgłasza się naruszenie RODO do UODO?',
        'Jak często wykonywane są automatyczne kopie zapasowe i w jakich regionach UE?',
        'Jaki jest kontakt do IOD, okres retencji logów oraz termin realizacji wniosków RODO?',
      ];
    }
    return [
      'Jakie są najważniejsze zasady i postanowienia w dokumencie ' + fname + '?',
      'Jakie kwoty, terminy lub wymagania wymieniono w ' + fname + '?',
      'Podsumuj kluczowe informacje zawarte na poszczególnych stronach ' + fname + '.',
    ];
  }

  function summarizeDocument(docInfo, pages) {
    const safePages = Array.isArray(pages) ? pages : [];
    const allText = safePages.join('\n');
    const words = allText.match(/[A-Za-z0-9ĄĆĘŁŃÓŚŹŻąćęłńóśźż]+/g) || [];
    const wordCount = words.length;
    const readMinutes = Math.max(1, Math.round(wordCount / 200));

    return {
      document_id: docInfo.id,
      filename: docInfo.filename,
      page_count: docInfo.page_count || safePages.length,
      word_count: wordCount,
      estimated_read_minutes: readMinutes,
      key_highlights: extractDocumentHighlights(safePages),
      extracted_facts: extractDocumentFacts(safePages),
      suggested_questions: buildDocStarterQuestions(docInfo),
    };
  }

  function synthesizeCompareSummary(question, hits) {
    if (!hits || !hits.length) {
      return 'Brak wzmianki w tym dokumencie.';
    }
    const queryStemSet = new Set(tokenizeContentWords(question));
    const linesOut = [];
    const seen = new Set();

    hits.forEach(function (hit) {
      const tag = '[str. ' + hit.chunk.page_number + ']';
      const rawLines = String(hit.excerpt || '')
        .split('\n')
        .map(function (ln) {
          return ln.replace(/^[•\-*]\s*/, '').trim();
        })
        .filter(function (ln) {
          return ln.length >= 16;
        });

      const ranked = rawLines
        .map(function (ln, idx) {
          const stems = new Set(tokenizeContentWords(ln));
          let overlap = 0;
          stems.forEach(function (s) {
            if (queryStemSet.has(s)) overlap += 1;
          });
          return { line: ln, overlap: overlap, idx: idx };
        })
        .sort(function (a, b) {
          if (b.overlap !== a.overlap) return b.overlap - a.overlap;
          return a.idx - b.idx;
        });

      const best = ranked[0] ? ranked[0].line : String(hit.excerpt || '').trim();
      const key = foldPolish(best).slice(0, 80);
      if (best && !seen.has(key) && linesOut.length < 2) {
        seen.add(key);
        linesOut.push('- ' + best + ' ' + tag);
      }
    });

    return linesOut.length ? linesOut.join('\n') : String(hits[0].excerpt || '').trim();
  }

  function getHeaderCaseInsensitive(headers, name) {
    if (!headers) return '';
    const target = name.toLowerCase();
    const keys = Object.keys(headers);
    for (let i = 0; i < keys.length; i += 1) {
      if (keys[i].toLowerCase() === target) {
        return String(headers[keys[i]] || '');
      }
    }
    return '';
  }

  async function handleRequest(method, path, body, headers) {
    ensureInitialized();
    const upperMethod = String(method || 'GET').toUpperCase();
    const cleanPath = String(path || '').split('?')[0];

    // GET /api/health
    if (upperMethod === 'GET' && cleanPath === '/api/health') {
      return makeResponse(200, {
        status: 'ok',
        mode: 'demo',
        documents_count: store.documents.length,
        version: '1.3.0',
      });
    }

    // GET /api/analytics
    if (upperMethod === 'GET' && cleanPath === '/api/analytics') {
      return makeResponse(200, snapshotAnalytics());
    }

    // POST /api/search
    if (upperMethod === 'POST' && cleanPath === '/api/search') {
      const searchStart = nowMsPerf();
      let payload = body;
      if (typeof body === 'string') {
        try {
          payload = JSON.parse(body);
        } catch (_err) {
          return makeResponse(400, { detail: 'Nieprawidłowy format JSON żądania.' });
        }
      }

      const query = String((payload && payload.query) || '').trim();
      if (query.length < 2 || query.length > 200) {
        return makeResponse(422, { detail: 'Fraza wyszukiwania musi mieć od 2 do 200 znaków.' });
      }

      const limit = Math.max(1, Math.min(50, parseInt(payload && payload.limit, 10) || 20));
      const documentIds = Array.isArray(payload && payload.document_ids)
        ? Array.from(new Set(payload.document_ids))
        : null;

      const found = searchPhraseAcrossPages(query, documentIds, limit);
      const searchLatency = Number(Math.max(0.1, nowMsPerf() - searchStart).toFixed(1));
      analytics.searchQueries += 1;

      return makeResponse(200, {
        query: query,
        total_matches: found.totalMatches,
        latency_ms: searchLatency,
        results: found.results,
      });
    }

    // GET /api/status
    if (upperMethod === 'GET' && cleanPath === '/api/status') {
      const totalPages = store.documents.reduce(function (acc, d) {
        return acc + (d.page_count || 0);
      }, 0);
      return makeResponse(200, {
        mode: 'demo',
        model: MODEL_LABEL,
        documents_count: store.documents.length,
        total_pages: totalPages,
        total_chunks: store.chunks.length,
        rate_limit: peekRateLimit(),
      });
    }

    // GET /api/documents
    if (upperMethod === 'GET' && cleanPath === '/api/documents') {
      return makeResponse(200, {
        documents: store.documents.slice(),
      });
    }

    // POST /api/documents/load-samples
    if (upperMethod === 'POST' && cleanPath === '/api/documents/load-samples') {
      const loadedCount = loadSamplesIntoStore();
      return makeResponse(200, {
        documents: store.documents.slice(),
        loaded_count: loadedCount,
      });
    }

    // POST /api/documents/upload
    if (upperMethod === 'POST' && cleanPath === '/api/documents/upload') {
      const rlCheck = consumeRateLimit();
      if (!rlCheck.allowed) {
        analytics.rateLimitedRequests += 1;
        return makeResponse(
          429,
          {
            detail: rlCheck.detail,
            retry_after_seconds: rlCheck.retryAfter,
            rate_limit: rlCheck.rateLimit,
          },
          {
            'Retry-After': rlCheck.retryAfter,
            'X-RateLimit-Limit': rlCheck.rateLimit.limit_per_minute,
            'X-RateLimit-Remaining': rlCheck.rateLimit.remaining_minute,
            'X-RateLimit-Reset': rlCheck.rateLimit.reset_seconds,
          }
        );
      }

      const file = body && typeof body.get === 'function' ? body.get('file') : null;
      if (!file || !file.name) {
        return makeResponse(400, { detail: 'Nie przesłano pliku PDF.' });
      }
      if (!String(file.name).toLowerCase().endsWith('.pdf')) {
        return makeResponse(400, { detail: 'Dozwolone są wyłącznie pliki z rozszerzeniem .pdf.' });
      }
      if (file.size > MAX_UPLOAD_BYTES) {
        return makeResponse(413, { detail: 'Plik przekracza maksymalny rozmiar 10 MB.' });
      }
      if (file.size === 0) {
        return makeResponse(400, { detail: 'Przesłany plik PDF jest pusty.' });
      }

      try {
        const buffer = await file.arrayBuffer();
        const pages = await extractPdfPagesInBrowser(buffer);
        const newId = 'upload-' + Date.now() + '-' + Math.random().toString(36).slice(2, 8);
        const docInfo = indexDocument({
          id: newId,
          filename: file.name,
          size_bytes: file.size,
          is_sample: false,
          pages: pages,
        });
        return makeResponse(201, {
          document: docInfo,
          message:
            'Zaindeksowano ' +
            docInfo.filename +
            ' (' +
            docInfo.page_count +
            ' str., ' +
            docInfo.chunk_count +
            ' fragmentów) w sesji przeglądarki.',
        });
      } catch (err) {
        return makeResponse(400, {
          detail: err && err.message ? err.message : 'Nieprawidłowy plik PDF.',
        });
      }
    }

    // GET /api/documents/{doc_id}/summary
    if (upperMethod === 'GET') {
      const summaryMatch = cleanPath.match(/^\/api\/documents\/([^/]+)\/summary$/);
      if (summaryMatch) {
        const docId = decodeURIComponent(summaryMatch[1]);
        const docInfo = store.documents.find(function (d) {
          return d.id === docId;
        });
        const pages = store.pagesByDocId[docId];
        if (!docInfo || !pages) {
          return makeResponse(404, { detail: 'Nie znaleziono dokumentu o podanym ID.' });
        }
        return makeResponse(200, summarizeDocument(docInfo, pages));
      }
    }

    // GET /api/documents/{doc_id}/pages/{page_number}
    if (upperMethod === 'GET') {
      const pageMatch = cleanPath.match(/^\/api\/documents\/([^/]+)\/pages\/([^/]+)$/);
      if (pageMatch) {
        const docId = decodeURIComponent(pageMatch[1]);
        const pageStr = decodeURIComponent(pageMatch[2]);
        const docInfo = store.documents.find(function (d) {
          return d.id === docId;
        });
        const pages = store.pagesByDocId[docId];
        if (!docInfo || !pages) {
          return makeResponse(404, { detail: 'Nie znaleziono dokumentu o podanym ID.' });
        }
        if (!/^\d+$/.test(pageStr)) {
          return makeResponse(404, { detail: 'Nieprawidłowy numer strony.' });
        }
        const pageNum = parseInt(pageStr, 10);
        if (pageNum < 1 || pageNum > pages.length) {
          return makeResponse(404, {
            detail:
              'Strona ' +
              pageNum +
              ' nie istnieje (dokument zawiera ' +
              pages.length +
              ' stron).',
          });
        }
        return makeResponse(200, {
          document_id: docInfo.id,
          filename: docInfo.filename,
          page_number: pageNum,
          total_pages: pages.length,
          text: pages[pageNum - 1],
        });
      }
    }

    // DELETE /api/documents/{id}
    if (upperMethod === 'DELETE' && cleanPath.startsWith('/api/documents/')) {
      const docId = decodeURIComponent(cleanPath.slice('/api/documents/'.length));
      const beforeLen = store.documents.length;
      store.documents = store.documents.filter(function (d) {
        return d.id !== docId;
      });
      if (store.documents.length === beforeLen) {
        return makeResponse(404, { detail: 'Nie znaleziono dokumentu o podanym ID.' });
      }
      delete store.pagesByDocId[docId];
      store.chunks = store.chunks.filter(function (c) {
        return c.document_id !== docId;
      });
      return makeResponse(200, { deleted: true, id: docId });
    }

    // POST /api/compare
    if (upperMethod === 'POST' && cleanPath === '/api/compare') {
      const startTime = nowMsPerf();
      let payload = body;
      if (typeof body === 'string') {
        try {
          payload = JSON.parse(body);
        } catch (_err) {
          return makeResponse(400, { detail: 'Nieprawidłowy format JSON żądania.' });
        }
      }

      const question = String((payload && payload.question) || '').trim();
      if (question.length < 2 || question.length > 1000) {
        return makeResponse(422, { detail: 'Pytanie musi mieć od 2 do 1000 znaków.' });
      }

      const rlCheck = consumeRateLimit();
      if (!rlCheck.allowed) {
        analytics.rateLimitedRequests += 1;
        return makeResponse(
          429,
          {
            detail: rlCheck.detail,
            retry_after_seconds: rlCheck.retryAfter,
            rate_limit: rlCheck.rateLimit,
          },
          {
            'Retry-After': rlCheck.retryAfter,
            'X-RateLimit-Limit': rlCheck.rateLimit.limit_per_minute,
            'X-RateLimit-Remaining': rlCheck.rateLimit.remaining_minute,
            'X-RateLimit-Reset': rlCheck.rateLimit.reset_seconds,
          }
        );
      }

      const topKPerDoc = Math.max(
        1,
        Math.min(4, parseInt(payload && payload.top_k_per_doc, 10) || 2)
      );
      let targetDocs = store.documents.slice();
      if (Array.isArray(payload && payload.document_ids)) {
        const orderedIds = Array.from(new Set(payload.document_ids));
        targetDocs = orderedIds
          .map(function (id) {
            return store.documents.find(function (d) {
              return d.id === id;
            });
          })
          .filter(Boolean);
      }
      targetDocs = targetDocs.slice(0, 6);

      const allCitations = [];
      const items = targetDocs.map(function (doc) {
        const docChunks = store.chunks.filter(function (c) {
          return c.document_id === doc.id;
        });
        const hits = searchChunks(question, docChunks, null, topKPerDoc);
        const citations = hits.map(function (h) {
          const cObj = {
            document_id: h.chunk.document_id,
            filename: h.chunk.filename,
            page_number: h.chunk.page_number,
            chunk_index: h.chunk.chunk_index,
            excerpt: h.excerpt,
            score: h.score,
          };
          allCitations.push(cObj);
          return cObj;
        });
        const conf = computeConfidence(question, hits);
        return {
          document_id: doc.id,
          filename: doc.filename,
          found: hits.length > 0,
          confidence_score: conf.score,
          confidence_level: conf.level,
          summary: synthesizeCompareSummary(question, hits),
          citations: citations,
        };
      });

      items.sort(function (a, b) {
        if (a.found !== b.found) return a.found ? -1 : 1;
        if (b.confidence_score !== a.confidence_score) {
          return b.confidence_score - a.confidence_score;
        }
        return a.filename.localeCompare(b.filename);
      });

      const matchedDocs = items.filter(function (it) {
        return it.found;
      }).length;
      const latencyMs = Number(Math.max(0.1, nowMsPerf() - startTime).toFixed(1));
      recordAskAnalytics(matchedDocs > 0, latencyMs, allCitations);

      return makeResponse(
        200,
        {
          question: question,
          latency_ms: latencyMs,
          compared_count: items.length,
          matched_documents: matchedDocs,
          items: items,
          rate_limit: rlCheck.rateLimit,
        },
        {
          'X-RateLimit-Limit': rlCheck.rateLimit.limit_per_minute,
          'X-RateLimit-Remaining': rlCheck.rateLimit.remaining_minute,
          'X-RateLimit-Reset': rlCheck.rateLimit.reset_seconds,
        }
      );
    }

    // POST /api/ask
    if (upperMethod === 'POST' && cleanPath === '/api/ask') {
      const startTime = nowMsPerf();

      const providerHeader = getHeaderCaseInsensitive(headers, 'X-LLM-Provider').toLowerCase();
      if (providerHeader === 'gemini' || providerHeader === 'openai') {
        return makeResponse(400, {
          detail:
            'Tryb GitHub Pages LiveDemo działa w 100% w przeglądarce bez serwera backendowego. ' +
            'Przełącz dostawcę na „Domyślny serwera” lub „Tryb Demo”, albo wdróż backend FastAPI (Render / Hugging Face Spaces / Docker), aby korzystać z własnego klucza Gemini/OpenAI.',
        });
      }

      const rlCheck = consumeRateLimit();
      if (!rlCheck.allowed) {
        analytics.rateLimitedRequests += 1;
        return makeResponse(
          429,
          {
            detail: rlCheck.detail,
            retry_after_seconds: rlCheck.retryAfter,
            rate_limit: rlCheck.rateLimit,
          },
          {
            'Retry-After': rlCheck.retryAfter,
            'X-RateLimit-Limit': rlCheck.rateLimit.limit_per_minute,
            'X-RateLimit-Remaining': rlCheck.rateLimit.remaining_minute,
            'X-RateLimit-Reset': rlCheck.rateLimit.reset_seconds,
          }
        );
      }

      let payload = body;
      if (typeof body === 'string') {
        try {
          payload = JSON.parse(body);
        } catch (_err) {
          return makeResponse(400, { detail: 'Nieprawidłowy format JSON żądania.' });
        }
      }

      const question = String((payload && payload.question) || '').trim();
      if (question.length < 2 || question.length > 1000) {
        return makeResponse(422, { detail: 'Pytanie musi mieć od 2 do 1000 znaków.' });
      }

      const topK = Math.max(1, Math.min(8, parseInt(payload && payload.top_k, 10) || 4));
      const documentIds = Array.isArray(payload && payload.document_ids)
        ? Array.from(new Set(payload.document_ids))
        : null;

      const candidateCount = Array.isArray(documentIds)
        ? store.chunks.filter(function (c) {
            return documentIds.indexOf(c.document_id) !== -1;
          }).length
        : store.chunks.length;

      const hits = searchChunks(question, store.chunks, documentIds, topK);
      const synthesis = synthesizeGroundedAnswer(question, hits);
      const citations = hits.map(function (h) {
        return {
          document_id: h.chunk.document_id,
          filename: h.chunk.filename,
          page_number: h.chunk.page_number,
          chunk_index: h.chunk.chunk_index,
          excerpt: h.excerpt,
          score: h.score,
        };
      });

      const confidence = computeConfidence(question, hits);
      const followups = generateFollowupQuestions(question, hits);
      const latencyMs = Number(Math.max(0.1, nowMsPerf() - startTime).toFixed(1));
      recordAskAnalytics(synthesis.found_in_documents, latencyMs, citations);

      return makeResponse(
        200,
        {
          answer: synthesis.answer,
          citations: citations,
          found_in_documents: synthesis.found_in_documents,
          mode: 'demo',
          model_used: MODEL_LABEL,
          rate_limit: rlCheck.rateLimit,
          latency_ms: latencyMs,
          searched_chunks: candidateCount,
          confidence_score: confidence.score,
          confidence_level: confidence.level,
          suggested_followups: followups,
        },
        {
          'X-RateLimit-Limit': rlCheck.rateLimit.limit_per_minute,
          'X-RateLimit-Remaining': rlCheck.rateLimit.remaining_minute,
          'X-RateLimit-Reset': rlCheck.rateLimit.reset_seconds,
        }
      );
    }

    return makeResponse(404, { detail: 'Nieobsługiwany endpoint w trybie LiveDemo.' });
  }

  global.RagDemoAdapter = {
    handle: handleRequest,
    modelLabel: MODEL_LABEL,
  };
})(window);
