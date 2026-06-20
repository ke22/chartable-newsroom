"""
Portal Registry — shared source-of-truth for data validation agent (B) and portal monitor (C).

Each PortalEntry maps a stable key to a Taiwan government portal. Each entry holds a
`datasets` list of DatasetEntry objects — one entry per distinct downloadable dataset
the portal publishes. Both data_validation_agent and portal_monitor import PORTAL_REGISTRY.
"""

from dataclasses import dataclass, field


@dataclass
class SchemaHint:
    required_columns: list[str]


@dataclass
class DatasetEntry:
    """One downloadable dataset within a portal. Carries dimension fields for semantic matching."""

    label: str
    dataset_url: str | None
    fetch_strategy: str  # csv_download | excel_download | json_api | html_table
    schema_hint: SchemaHint
    metric: list[str]    # primary measure keywords e.g. ["薪資", "工資", "月薪"]
    scope: list[str]     # population/sector keywords e.g. ["受僱員工"]
    geo: list[str]       # geographic keywords e.g. ["全國"]
    time_period: str     # annual | quarterly | monthly

    def __post_init__(self) -> None:
        _VALID_STRATEGIES = {"csv_download", "excel_download", "json_api", "html_table"}
        _VALID_PERIODS = {"annual", "quarterly", "monthly"}
        if self.fetch_strategy not in _VALID_STRATEGIES:
            raise ValueError(
                f"DatasetEntry.fetch_strategy must be one of {_VALID_STRATEGIES}, "
                f"got {self.fetch_strategy!r}"
            )
        if self.time_period not in _VALID_PERIODS:
            raise ValueError(
                f"DatasetEntry.time_period must be one of {_VALID_PERIODS}, "
                f"got {self.time_period!r}"
            )


@dataclass
class PortalEntry:
    agency: str
    base_url: str
    search_patterns: list[str]
    fetch_strategy: str   # kept for backward compat; prefer DatasetEntry.fetch_strategy
    expected_update: str  # annual | quarterly | monthly
    schema_hint: SchemaHint
    datasets: list[DatasetEntry] = field(default_factory=list)
    # Deprecated: use datasets[0].dataset_url instead. Kept for portal monitor fallback.
    dataset_url: str | None = None

    def __post_init__(self) -> None:
        _VALID_STRATEGIES = {"csv_download", "excel_download", "json_api", "html_table"}
        _VALID_UPDATES = {"annual", "quarterly", "monthly"}
        missing = [
            f for f in ("agency", "base_url", "search_patterns", "fetch_strategy", "expected_update")
            if not getattr(self, f)
        ]
        if missing:
            raise ValueError(f"PortalEntry missing required fields: {missing}")
        if self.fetch_strategy not in _VALID_STRATEGIES:
            raise ValueError(f"fetch_strategy must be one of {_VALID_STRATEGIES}, got {self.fetch_strategy!r}")
        if self.expected_update not in _VALID_UPDATES:
            raise ValueError(f"expected_update must be one of {_VALID_UPDATES}, got {self.expected_update!r}")
        if not self.datasets:
            raise ValueError(f"PortalEntry '{self.agency}' must have at least one DatasetEntry in datasets")


PORTAL_REGISTRY: dict[str, PortalEntry] = {
    "mol_salary": PortalEntry(
        agency="勞動部",
        base_url="https://www.mol.gov.tw/statistics/19111/",
        dataset_url="https://statdb.mol.gov.tw/html/s3/svy12/1235003.ods",
        search_patterns=["勞動部", "薪資", "工資", "薪酬", "月薪", "年薪"],
        fetch_strategy="excel_download",
        expected_update="annual",
        schema_hint=SchemaHint(required_columns=["薪資"]),
        datasets=[
            DatasetEntry(
                label="薪資調查 ODS",
                dataset_url="https://statdb.mol.gov.tw/html/s3/svy12/1235003.ods",
                fetch_strategy="excel_download",
                schema_hint=SchemaHint(required_columns=["薪資"]),
                metric=["薪資", "工資", "月薪", "年薪", "實質薪資", "名目薪資"],
                scope=["受僱員工", "工業及服務業", "全體受僱"],
                geo=["全國", "臺灣"],
                time_period="annual",
            ),
        ],
    ),
    "dgbas_gdp": PortalEntry(
        agency="主計總處",
        base_url="https://www.dgbas.gov.tw/ct.asp?xItem=15408&ctNode=4944",
        dataset_url="https://ws.dgbas.gov.tw/001/Upload/463/relfile/10980/235209/t1-1.xlsx",
        search_patterns=["主計總處", "主計處", "GDP", "國內生產毛額", "經濟成長率", "GDP統計"],
        fetch_strategy="excel_download",
        expected_update="quarterly",
        schema_hint=SchemaHint(required_columns=["年別", "GDP"]),
        datasets=[
            DatasetEntry(
                label="GDP季報 XLSX",
                dataset_url="https://ws.dgbas.gov.tw/001/Upload/463/relfile/10980/235209/t1-1.xlsx",
                fetch_strategy="excel_download",
                schema_hint=SchemaHint(required_columns=["年別", "GDP"]),
                metric=["GDP", "國內生產毛額", "經濟成長率", "實質GDP", "名目GDP"],
                scope=["臺灣", "全體產業"],
                geo=["全國", "臺灣"],
                time_period="quarterly",
            ),
        ],
    ),
    "motc_tourism": PortalEntry(
        agency="交通部觀光署",
        base_url="https://stat.taiwan.net.tw",
        dataset_url="https://stat.taiwan.net.tw/data/opendata/7",
        search_patterns=["觀光署", "旅宿", "來台旅客", "出國旅遊", "旅遊統計", "交通部觀光"],
        fetch_strategy="csv_download",
        expected_update="monthly",
        schema_hint=SchemaHint(required_columns=["居住地區", "旅客"]),
        datasets=[
            DatasetEntry(
                label="來台旅客統計 CSV",
                dataset_url="https://stat.taiwan.net.tw/data/opendata/7",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["居住地區", "旅客"]),
                metric=["旅客人數", "來台旅客", "出境旅客", "觀光客", "旅遊人次"],
                scope=["旅宿業", "旅遊", "觀光"],
                geo=["全國", "臺灣"],
                time_period="monthly",
            ),
        ],
    ),
    "mof_trade": PortalEntry(
        agency="財政部",
        base_url="https://www.mof.gov.tw/singlehtml/384",
        dataset_url="https://web02.mof.gov.tw/njswww/webMain.aspx?sys=220&ym=9000&kind=21&type=4&funid=i8101&cycle=41&outmode=12&compmode=00&outkind=1&fld0=1&codlst0=11001001&utf=1",
        search_patterns=["財政部", "進出口統計", "貿易統計", "關稅收入", "進口值", "出口值"],
        fetch_strategy="csv_download",
        expected_update="monthly",
        schema_hint=SchemaHint(required_columns=["出口總值", "進口總值"]),
        datasets=[
            DatasetEntry(
                label="進出口貿易統計 CSV",
                dataset_url="https://web02.mof.gov.tw/njswww/webMain.aspx?sys=220&ym=9000&kind=21&type=4&funid=i8101&cycle=41&outmode=12&compmode=00&outkind=1&fld0=1&codlst0=11001001&utf=1",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["出口總值", "進口總值"]),
                metric=["出口值", "進口值", "貿易順差", "貿易逆差", "出口總值", "進口總值"],
                scope=["貿易", "進出口", "關稅"],
                geo=["全國", "臺灣"],
                time_period="monthly",
            ),
        ],
    ),
    "moea_industry": PortalEntry(
        agency="經濟部",
        base_url="https://www.moea.gov.tw/MNS/populace/statistics/Statistics.aspx",
        dataset_url="https://service.moea.gov.tw/EE520/opendata/%E7%B6%93%E6%BF%9F%E9%83%A8%E7%B5%B1%E8%A8%88%E8%99%95_%E8%A3%BD%E9%80%A0%E6%A5%AD%E7%94%9F%E7%94%A2%E5%83%B9%E5%80%BC%E6%8C%87%E6%95%B8.csv",
        search_patterns=["經濟部", "工業生產", "製造業", "工業統計", "製造業指數"],
        fetch_strategy="csv_download",
        expected_update="monthly",
        schema_hint=SchemaHint(required_columns=["統計值", "指數"]),
        datasets=[
            DatasetEntry(
                label="製造業生產價值指數 CSV",
                dataset_url="https://service.moea.gov.tw/EE520/opendata/%E7%B6%93%E6%BF%9F%E9%83%A8%E7%B5%B1%E8%A8%88%E8%99%95_%E8%A3%BD%E9%80%A0%E6%A5%AD%E7%94%9F%E7%94%A2%E5%83%B9%E5%80%BC%E6%8C%87%E6%95%B8.csv",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["統計值", "指數"]),
                metric=["工業生產指數", "製造業", "生產價值指數", "生產指數"],
                scope=["製造業", "工業"],
                geo=["全國", "臺灣"],
                time_period="monthly",
            ),
        ],
    ),
    "moi_population": PortalEntry(
        agency="內政部",
        base_url="https://www.moi.gov.tw/stat/",
        dataset_url="https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/444B4051-AD04-4874-9CFF-CD8D12EA2D0A/resource/A4C4FC3A-8C07-4928-8D20-AAA129194312/download",
        search_patterns=["內政部", "人口統計", "出生率", "死亡率", "自然增加率", "結婚率", "離婚率", "戶籍"],
        fetch_strategy="csv_download",
        expected_update="monthly",
        schema_hint=SchemaHint(required_columns=["人口數"]),
        datasets=[
            DatasetEntry(
                label="人口統計 CSV",
                dataset_url="https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/444B4051-AD04-4874-9CFF-CD8D12EA2D0A/resource/A4C4FC3A-8C07-4928-8D20-AAA129194312/download",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["人口數"]),
                metric=["人口數", "出生率", "死亡率", "自然增加率", "結婚率", "離婚率", "戶籍人口"],
                scope=["全體人口", "戶籍人口"],
                geo=["全國", "臺灣"],
                time_period="monthly",
            ),
        ],
    ),
    "doi_election": PortalEntry(
        agency="中選會",
        base_url="https://db.cec.gov.tw",
        # civic-tech mirror of db.cec.gov.tw (kiang); official site has no direct CSV download
        dataset_url="https://raw.githubusercontent.com/kiang/db.cec.gov.tw/master/report1.csv",
        search_patterns=["中選會", "選舉委員會", "投票率", "選舉結果", "得票率", "當選票數"],
        fetch_strategy="csv_download",
        expected_update="annual",
        schema_hint=SchemaHint(required_columns=["得票數", "得票率"]),
        datasets=[
            DatasetEntry(
                label="選舉結果 CSV (kiang mirror)",
                dataset_url="https://raw.githubusercontent.com/kiang/db.cec.gov.tw/master/report1.csv",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["得票數", "得票率"]),
                metric=["得票數", "得票率", "投票率", "當選", "選舉結果"],
                scope=["選民", "候選人", "政黨"],
                geo=["全國", "縣市", "臺灣"],
                time_period="annual",
            ),
        ],
    ),
    "cbc_rates": PortalEntry(
        agency="中央銀行",
        base_url="https://www.cbc.gov.tw/tw/cp-520-948-54A6C-1.html",
        dataset_url="https://www.cbc.gov.tw/Public/Data/opendata/webF1.csv",
        search_patterns=["中央銀行", "央行", "利率", "匯率", "外匯存底", "重貼現率", "基準利率"],
        fetch_strategy="csv_download",
        expected_update="monthly",
        schema_hint=SchemaHint(required_columns=["調整日期", "重貼現率"]),
        datasets=[
            DatasetEntry(
                label="重貼現率 CSV",
                dataset_url="https://www.cbc.gov.tw/Public/Data/opendata/webF1.csv",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["調整日期", "重貼現率"]),
                metric=["重貼現率", "利率", "匯率", "外匯存底", "基準利率", "短期融通利率"],
                scope=["金融業", "銀行", "貨幣"],
                geo=["全國", "臺灣"],
                time_period="monthly",
            ),
        ],
    ),
    "fsc_market": PortalEntry(
        agency="金管會",
        base_url="https://www.fsc.gov.tw/ch/home.jsp?id=131",
        # TWSE daily TAIEX index via official open data endpoint
        dataset_url="https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data",
        search_patterns=["金管會", "金融監督", "上市家數", "股市統計", "保險", "銀行放款"],
        fetch_strategy="csv_download",
        expected_update="monthly",
        schema_hint=SchemaHint(required_columns=["收盤指數"]),
        datasets=[
            DatasetEntry(
                label="加權股價指數 TAIEX CSV",
                dataset_url="https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["收盤指數"]),
                metric=["加權指數", "收盤指數", "股市", "TAIEX", "股價指數", "大盤"],
                scope=["股市", "上市公司", "證券"],
                geo=["臺灣", "全國"],
                time_period="monthly",
            ),
        ],
    ),
    "rsf_press_freedom": PortalEntry(
        agency="RSF 無國界記者",
        base_url="https://rsf.org/en/index",
        # Our World in Data hosts the official RSF data as CSV (updated annually)
        dataset_url="https://ourworldindata.org/grapher/press-freedom-index-rsf.csv?v=1&csvType=full&useColumnShortNames=false",
        search_patterns=["RSF", "無國界記者", "新聞自由指數", "新聞自由排名", "press freedom index"],
        fetch_strategy="csv_download",
        expected_update="annual",
        schema_hint=SchemaHint(required_columns=["Entity", "Press Freedom Index"]),
        datasets=[
            DatasetEntry(
                label="RSF Press Freedom Index CSV",
                dataset_url="https://ourworldindata.org/grapher/press-freedom-index-rsf.csv?v=1&csvType=full&useColumnShortNames=false",
                fetch_strategy="csv_download",
                schema_hint=SchemaHint(required_columns=["Entity", "Press Freedom Index"]),
                metric=["新聞自由", "排名", "分數", "press freedom", "index", "新聞自由指數"],
                scope=["媒體", "記者", "新聞"],
                geo=["全球", "臺灣", "Taiwan"],
                time_period="annual",
            ),
        ],
    ),
}


def lookup_by_text(text: str) -> PortalEntry | None:
    """Return the first PortalEntry whose search_patterns appear in text, or None."""
    for entry in PORTAL_REGISTRY.values():
        if any(pattern in text for pattern in entry.search_patterns):
            return entry
    return None


_REQUIRED_KEYS = {
    "mol_salary", "dgbas_gdp", "motc_tourism", "mof_trade", "moea_industry",
    "moi_population", "doi_election", "cbc_rates", "fsc_market", "rsf_press_freedom",
}
_missing_keys = _REQUIRED_KEYS - set(PORTAL_REGISTRY.keys())
if _missing_keys:
    raise ValueError(f"PORTAL_REGISTRY is missing required entries: {_missing_keys}")
