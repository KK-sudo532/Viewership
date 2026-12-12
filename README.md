BrightLight Consulting - Remittance case study: workings				
Source: Orders.csv (568,638 orders), Country.csv. Window = last 13 months of data: Apr-2012 to Apr-2013.				
				
How to use				
1. Sheets Q1_Paid_Orders and Q2_Senders have two yellow drop-downs (PayIn Country, PayOut Country) - these act as the slicers. 'All' = no filter.				
2. All figures on those sheets are formulas that read the 'Data' sheet (output of brightlight_analysis.py, one row per month x PayIn x PayOut selection).				
3. MoM %, YoY % and Repeat Rate % are live Excel formulas, not pasted values.				
				
Definitions (the case-study glossary was not included in the supplied PDF, so these are ASSUMPTIONS - please confirm)				
Paid Order: an order with a real OrderPaid date (1970/01/01 in the source = 'not set'). Reported in the month of OrderPaid.				
MoM % = Paid Orders this month / Paid Orders previous month - 1.				
YoY % = Paid Orders this month / Paid Orders same month a year earlier - 1.				
Monthly (transacting) Sender: distinct SenderKey with >=1 paid order in the month.				
Monthly Repeat Sender: distinct SenderKey with >=2 paid orders in the same month.				
Monthly Repeat Sender Rate % = Monthly Repeat Senders / Monthly Senders.				
Active Customer: distinct SenderKey with >=1 paid order in the trailing 12 months (including the reporting month).				
Country filters: PayIn = PayinCountryKey, PayOut = PayoutCountryKey, mapped via Country.csv.				
				
Caveats				
Apr-2013 is a PARTIAL month: the extract holds orders created up to 11-Apr-2013, so paid counts collapse after that date. Its MoM/YoY/repeat-rate are not comparable - see Data_Quality for a like-for-like view.				
Distinct-customer metrics are not additive across countries (a sender can use several PayOut countries) - always read them with the filter applied, never sum them.				
Not used for Q1/Q2: CustomerAquisitionCosts.csv, PayInPartnerCommercials.xlsx, shopping_trends files (relate to other tasks/datasets).				
