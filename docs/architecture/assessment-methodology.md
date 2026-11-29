# Assessment methodology framework

The engine separates data readiness, field observations, satellite-derived context, hydrogeological parameters and candidate network design. Each run stores its method/profile version, AOI, input identifiers and readiness snapshot. Derived narratives cannot alter numerical results.

Readiness statuses include available/validated, provisional, incomplete, missing, stale and blocked dependency. Counts are descriptive; they are not confidence percentages. Missing inputs remain missing.

The initial method is GALDIT screening. A versioned profile can hold weights, source-defined rating classes, units, scope and review. The reference weight vector is G=1, A=3, L=4, D=4, I=1, T=2. The formula is the sum of weight × rating divided by total weight. The service rejects an absent factor; it never rescales the remaining factors. No local rating classes are approved in the initial profile.

Every factor needs independent provenance: aquifer type and hydraulic properties from hydrogeology; groundwater head from a measured level tied to a documented vertical datum; distance from a source-verified shoreline; intrusion-impact factor from appropriate repeated groundwater chemistry; and aquifer thickness from documented subsurface data. Satellite surface metrics and uncalibrated sensor voltage cannot replace these inputs.

References: [USGS Circular 1262](https://pubs.usgs.gov/circ/2003/circ1262/index.html), [CWC coastal/deltaic salinity assessment report](https://cwc.gov.in/sites/default/files/Salinity_Report_Hydrology_CWC.pdf), [CGWB groundwater sampling and preservation SOP](https://cgwb.gov.in/cgwbpnm/public/uploads/documents/17426445011178270189file.pdf), [original GALDIT record (LNEC)](https://repositorio.lnec.pt/jspui/handle/123456789/5798), [GALDIT indicator description (IAHS)](https://iahs.info/Publications-News/?dmsSearch_pubno=310).
