# Analyst trial for Nexus

Test whether the peer workspace helps an analyst produce a cited briefing faster while maintaining the quality of evidence. Recruit at least three analysts for an exploratory pilot. Assign each a code and keep raw responses private. Report sample size, paired outcomes and any incomplete sessions.

## Briefing task

For both issuers in your assigned packet, identify one disclosed operational use and one uncertainty that requires follow-up. Provide the accession link and the relevant short passage for each assertion. Explain in one sentence whether the report states a current use, a commitment or a possible future action. If you cannot find supporting evidence within the time limit, record the gap. Finish with the first diligence question you would ask.

| Packet | Annual reports |
| --- | --- |
| A | FICO filed 2022-11-09 and Keysight filed 2024-12-17. [FICO](https://www.sec.gov/Archives/edgar/data/814547/000081454722000016/0000814547-22-000016-index.htm) · [Keysight](https://www.sec.gov/Archives/edgar/data/1601046/000160104624000159/0001601046-24-000159-index.htm) |
| B | SAP filed 2025-02-27 and Trip.com filed 2023-03-27. [SAP](https://www.sec.gov/Archives/edgar/data/1000184/000110465925017815/0001104659-25-017815-index.htm) · [Trip.com](https://www.sec.gov/Archives/edgar/data/1269238/000119312523080422/0001193125-23-080422-index.htm) |

## Run the trial

1. Use the same device and internet access for both sessions. Give each participant a two-minute practice task on a different issuer. Start timing after handing over the assigned packet. Allow up to 12 minutes per packet.
2. Give participants the SEC links in both conditions. In the baseline condition, participants can navigate and search the supplied SEC reports. In the Nexus condition, they can also use Peer research, historical filing selection, saved excerpts and brief export.
3. Rotate assignments in sequence across participants to balance order and packet difficulty. Use A baseline then B Nexus, B baseline then A Nexus, A Nexus then B baseline, and B Nexus then A baseline.
4. Record actual elapsed seconds and mark timeouts at 720 seconds. Ask participants to submit the same briefing fields in each condition. Strip app branding and give anonymized submissions to a reviewer who is unaware of condition. The reviewer may credit alternate passages that meet the rubric.

## Grade and analyze

For each issuer, award one point each for a concrete operational use, a verified citation that supports it, a grounded uncertainty with a verified citation, and an accurate distinction between observed use, commitment and hypothetical language. The total is 0–8. Count unsupported claims separately. Award a grounded absence finding when the participant identifies what they reviewed and the reviewer confirms the available evidence supports abstaining. Check the diligence question for relevance and capture it as qualitative feedback.

Use this header for one private record per packet. Pair records by participant code.

```csv
participant_code,packet,condition,order,elapsed_seconds,timeout,quality_points,unsupported_claims,reviewer_notes
```

Report the median paired change in time and in quality, the number of pairs favoring Nexus, timeouts and unsupported claims. Show each participant's paired time and quality in anonymized form with consent. With a small sample, treat results as directional. If Nexus saves time but quality declines, identify the error types before changing how evidence is presented.

The protocol is ready for recruitment. Participant results have yet to be collected.
