/** What the panel on Home shows. Written by hand from the sources named here, so it works offline.
 *  Add an item only after reading its source. Incidents without a cost: the sources disagree, or give none. */
export type Fact = { title: string; year: string; text: string; cost?: string; source: string; url: string; more?: { source: string; url: string } }

export const INCIDENTS: Fact[] = [
  { title: 'Knight Capital', year: '2012', text: 'New code was not copied to one of eight servers, so old code ran again.', cost: 'Over $460 million in about 45 minutes',
    source: 'US SEC', url: 'https://www.sec.gov/news/press-release/2013-222' },
  { title: 'Vancouver Stock Exchange', year: '1983', text: 'The index was cut to three decimals on every trade. The same kind of mistake LegacyGuard looks for: cutting off instead of rounding.', cost: 'It showed 524.811; the right value was 1098.892',
    source: 'Wikipedia', url: 'https://en.wikipedia.org/wiki/Vancouver_Stock_Exchange' },
  { title: 'RBS, NatWest and Ulster Bank', year: '2012', text: 'An upgrade of the batch scheduler did not work with the version before it. At least 6.5 million UK customers were affected.', cost: '£56 million in fines (FCA £42m, PRA £14m)',
    source: 'UK FCA', url: 'https://www.fca.org.uk/news/press-releases/fca-fines-rbs-natwest-and-ulster-bank-ltd-42m-for-it-failures' },
  { title: 'TSB', year: '2018', text: 'The move of a whole bank to a new IT platform failed.', cost: '£48.65 million fine, and £32.7 million paid to customers',
    source: 'UK FCA', url: 'https://www.fca.org.uk/news/press-releases/tsb-fined-48m-operational-resilience-failings' },
  { title: 'Ariane 5', year: '1996', text: 'Code reused from Ariane 4 put a 64-bit number into 16 bits.', cost: 'The rocket was lost',
    source: 'Inquiry report', url: 'https://www-users.cse.umn.edu/~arnold/disasters/ariane5rep.html' },
  { title: 'Mars Climate Orbiter', year: '1999', text: 'One program sent pound-force seconds; the other expected newton seconds.', cost: 'The spacecraft was lost',
    source: 'NASA mishap report', url: 'https://llis.nasa.gov/llis_lib/pdf/1009464main1_0641-mr.pdf' },
  { title: 'CrowdStrike', year: '2024', text: 'An update did not match the number of input fields the program supplied.', cost: 'More than 8 million Windows computers affected',
    source: 'CrowdStrike', url: 'https://www.crowdstrike.com/en-us/blog/channel-file-291-rca-available/',
    more: { source: 'Microsoft', url: 'https://blogs.microsoft.com/blog/2024/07/20/helping-our-customers-through-the-crowdstrike-outage/' } },
]

export const UPDATES: Fact[] = [
  { title: 'IBM Enterprise COBOL for z/OS 6.5', year: '13 June 2025', text: 'The compiler for IBM mainframes became available in version 6.5.',
    source: 'IBM', url: 'https://www.ibm.com/support/pages/ibm-enterprise-cobol-zos65x' },
  { title: 'GCC 15.1 speaks COBOL', year: '25 April 2025', text: 'The first GCC release with a COBOL compiler, gcobol.',
    source: 'GCC', url: 'https://gcc.gnu.org/pipermail/gcc-announce/2025/000185.html' },
  { title: 'GnuCOBOL 3.2', year: '28 July 2023', text: 'A new version of the free COBOL compiler. LegacyGuard runs on 3.1.2.',
    source: 'GNU', url: 'https://lists.gnu.org/archive/html/info-gnu/2023-07/msg00007.html' },
]

export const FACTS: Fact[] = [
  { title: 'One cent', year: 'In this app', text: "1000.40 at 15% a year is 12.50 a month in this COBOL program. Python's round() gives 12.51.",
    source: 'CBACT04C in AWS CardDemo', url: 'https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/main/app/cbl/CBACT04C.cbl' },
  { title: 'COBOL cuts, unless told to round', year: 'COBOL', text: 'Decimals that do not fit in the result are cut off, unless the statement says ROUNDED.',
    source: 'IBM', url: 'https://www.ibm.com/docs/en/cobol-zos/6.4.0?topic=operations-rounded-phrase' },
  { title: 'round(2.675, 2) is 2.67', year: 'Python', text: 'Not 2.68, and not a bug: most decimal fractions cannot be stored exactly as a float.',
    source: 'Python documentation', url: 'https://docs.python.org/3/library/functions.html#round' },
  { title: 'Three times 0.1 is not 0.3', year: 'Python', text: '0.1 + 0.1 + 0.1 == 0.3 is False with floats. Money needs decimals.',
    source: 'Python documentation', url: 'https://docs.python.org/3/tutorial/floatingpoint.html' },
  { title: 'Eighty columns', year: '1928', text: "IBM's punched card got 80 columns, like the card on this page.",
    source: 'IBM', url: 'https://www.ibm.com/history/punched-card' },
  { title: 'A committee made COBOL', year: '1959', text: 'CODASYL formed that year. COBOL came partly from FLOW-MATIC, a language by Grace Hopper.',
    source: 'IBM', url: 'https://www.ibm.com/think/topics/cobol' },
]

export const TOPICS = [
  { id: 'Incidents', about: 'What it cost when software changed. Not all of these were one-line changes.', items: INCIDENTS },
  { id: 'Updates', about: 'Releases of COBOL compilers, with their dates.', items: UPDATES },
  { id: 'Facts', about: 'Why a small difference in arithmetic matters.', items: FACTS },
] as const
