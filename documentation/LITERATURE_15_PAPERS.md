# BioPrint-AI — 15 Verified Reference Research Papers

All 15 peer-reviewed papers below are mapped directly to BioPrint-AI's four technical pillars and verified by DOI/publication metadata.

---

## A. Nail Bed Colorimetry, RGB/HSV Imaging & Non-Invasive Anaemia Screening (Papers 1–7)

1. **R. G. Mannino, D. R. Myers, E. A. Tyburski, et al.** (2018). *"Smartphone app for non-invasive detection of anemia using only patient-sourced photos."* **Nature Communications**, vol. 9, art. 4924.  
   - **DOI:** https://doi.org/10.1038/s41467-018-07262-2  
   - **Project Link:** Core clinical baseline showing fingernail-bed pixel colour correlates with haemoglobin without blood draws.

2. **Md. K. Hasan, N. Sakib, J. Field, R. R. Love, and S. I. Ahamed** (2017). *"A Novel Technique of Noninvasive Hemoglobin Level Measurement Using HSV Value of Fingertip Image."* **IEEE 41st Annual Computer Software and Applications Conference (COMPSAC)**, pp. 221–229.  
   - **DOI:** https://doi.org/10.1109/COMPSAC.2017.30  
   - **Project Link:** Supports BioPrint-AI's BGR-to-HSV conversion and HSV brightness/Value extraction pipeline (`image_processing.py`).

3. **J. W. Asare, P. Appiahene, E. T. Donkoh, and G. Dimauro** (2023). *"Iron deficiency anemia detection using machine learning models: A comparative study of fingernails, palm and conjunctiva of the eye images."* **Engineering Reports**, vol. 5, e12667.  
   - **DOI:** https://doi.org/10.1002/eng2.12667  
   - **Project Link:** Evaluates fingernail imaging alongside palm/conjunctiva datasets using classical ML classifiers including SVM.

4. **P. Appiahene, J. W. Asare, E. T. Donkoh, G. Dimauro, and R. Maglietta** (2023). *"Detection of iron deficiency anemia by medical images: a comparative study of machine learning algorithms."* **BioData Mining**.  
   - **DOI:** https://doi.org/10.1186/s13040-023-00319-z  
   - **Project Link:** Benchmarks ML classifier performance on medical imaging features for anaemia screening.

5. **B. Yakimov, K. Buiankin, G. Denisenko, Y. Shitova, A. Shkoda, and E. Shirshin** (2024). *"Diffuse reflectance spectroscopy and RGB-imaging: a comparative study of non-invasive haemoglobin assessment."* **Scientific Reports**, vol. 14, art. 22874.  
   - **DOI:** https://doi.org/10.1038/s41598-024-73084-6  
   - **Project Link:** Evaluates fingernail RGB-imaging vs. spectroscopy across 240 volunteers, explaining ambient-light sensitivity gaps noted in Section VII.

6. **Krithika S, A. K. R. Poreddy, T. Balakrishna, and P. Kokil** (2024). *"A Multi-input Deep Neural Network Framework for Non-invasive Detection of Anemia using Finger Nail Images."* **IEEE ICBSII Proceedings**.  
   - **DOI:** https://doi.org/10.1109/icbsii61384.2024.10564094  
   - **Project Link:** Supports selective red-channel emphasis and CIELAB ($L^*a^*b^*$) transition recommended for future BioPrint-AI updates.

7. **J. R. Navarro-Cabrera, M. A. Valles-Coral, M. E. Farro-Roque, N. Reátegui-Lozano, and L. Arévalo-Fasanando** (2025). *"Machine vision model using nail images for non-invasive detection of iron deficiency anemia in university students."* **Frontiers in Big Data**.  
   - **DOI:** https://doi.org/10.3389/fdata.2025.1557600 (PubMed PMID: `40271219`, PMCID: `PMC12015980`)  
   - **Project Link:** Demonstrates smartphone nail-image screening benchmarked against a clinical haemoglobin reference device (Rad-67).

---

## B. Capillary Refill Time (CRT) Video & OpenCV ROI Analysis (Papers 8–11)

8. **M. Tsunomura, T. Nagasawa, R. Takahashi, R. P. de Souza, K. Ogawa, N. Tsumura, and G. C. Cardoso** (2021). *"Smartphone measurement of Skin Capillary Refill Time."* **Proc. OSA Imaging and Applied Optics Congress**.  
   - **Project Link:** Establishes RGB smartphone video curve tracking across skin compression and reperfusion release.

9. **R. P. de Souza Bachour, E. L. Dias, and G. C. Cardoso** (2023). *"Skin-color-independent robust assessment of capillary refill time."* **Journal of Biophotonics**.  
   - **DOI:** https://doi.org/10.1002/jbio.202300063 (PubMed PMID: `37485975`)  
   - **Project Link:** Uses ROI Green-channel intensity and exponential recovery regression across skin phototypes I–VI.

10. **T. Nagasawa, K. Iwata, R. P. de Souza Bachour, K. Ogawa-Ochiai, N. Tsumura, and G. C. Cardoso** (2024). *"Quantitative capillary refill time with image-based finger force estimation."* **Medical Engineering & Physics**.  
    - **DOI:** https://doi.org/10.1016/j.medengphy.2024.104168 (PubMed PMID: `38692764`)  
    - **Project Link:** Addresses fingertip pressure/motion artifacts observed during BioPrint-AI's mid-clip compression window.

11. **C. Miyazawa, M. Shinozaki, Y. Miwa, S. Karasawa, T.-a. Nakada, Y. Nomura, and T. Nakaguchi** (2026). *"Smartphone-Based Quantitative Measurement of Capillary Refill Time."* **MDPI Instruments**, vol. 10, no. 1, art. 15.  
    - **DOI:** https://doi.org/10.3390/instruments10010015  
    - **Project Link:** Quantifies rear-camera ROI video curves, compression adequacy, and pulse-wave artifacts during reperfusion.

---

## C. ESP32, MAX30102 PPG & IoT Vital-Sign Telemetry (Papers 12–13)

12. **U. A. Contardi, M. Morikawa, B. Brunelli, and D. V. Thomaz** (2022). *"MAX30102 Photometric Biosensor Coupled to ESP32-Webserver Capabilities for Continuous Point of Care Oxygen Saturation and Heartrate Monitoring."* **2nd International Electronic Conference on Biosensors (MDPI)**.  
    - **DOI:** https://doi.org/10.3390/IECB2022-11114  
    - **Project Link:** Directly aligns with pairing MAX30102 optical sensing to an ESP32 web telemetry host.

13. **Krishnapriya G. and Prema S.** *"Cost-Effective IoT-Based Real-Time Vital Sign Monitoring: an Affordable Telehealth Solution."* **Telehealth and Medicine Today**.  
    - **DOI:** https://doi.org/10.30953/thmt.v10.611  
    - **Project Link:** Benchmarks affordable ESP32 + MAX30102 real-time heart-rate and vital-sign telemetry pipelines.

---

## D. Machine Learning Modeling & Dataset Validation Safeguards (Papers 14–15)

14. **C. Cortes and V. Vapnik** (1995). *"Support-vector networks."* **Machine Learning**, vol. 20, no. 3, pp. 273–297.  
    - **Project Link:** Foundational algorithm behind BioPrint-AI's guarded RBF `SVC` model in `backend/ml_model.py`.

15. **S. Kaufman, S. Rosset, C. Perlich, and O. Stitelman** (2012). *"Leakage in data mining: Formulation, detection, and avoidance."* **ACM Transactions on Knowledge Discovery from Data (TKDD)**, vol. 6, no. 4, art. 15.  
    - **Project Link:** Directly justifies BioPrint-AI's `StandardScaler`-inside-`Pipeline` encapsulation and strict unlabelled-data refusal gates.
