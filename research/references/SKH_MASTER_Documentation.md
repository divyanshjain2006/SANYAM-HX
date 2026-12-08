# SKH MASTER Documentation

Text: GEE, QGIS, check for research paper, videos, repo’s, possible solution and try to implement and prove them, try to implement each layer independently and make sure it passes all the tests

# SKH — Master Research & Development Document

PROPOSED TABLE OF CONTENTS

1. Project Overview
    - Executive summary
    - NASA challenge statement
    - Intended users
    - Project objectives and scope
    - Research question and proposed contributions
2. Scientific Foundations
    - Remote sensing fundamentals
    - Active-fire versus burned-area products
    - MODIS instrument and active-fire algorithm
    - VIIRS instrument and active-fire algorithm
    - Terra, Aqua, S-NPP, NOAA-20 and NOAA-21
    - Pixel geometry, scan and track
    - FRP, FRE and brightness temperature
3. Data Sources and Product Selection
    - NASA FIRMS
    - LAADS DAAC
    - LP DAAC and Earthdata Search
    - Product and collection versions
    - Standard versus NRT processing
    - Data-access and licensing requirements
4. Literature Review
    - MODIS active-fire research
    - VIIRS active-fire research
    - Cross-sensor comparisons
    - FRP observation operators
    - Detection limits and observation opportunity
    - Existing tools and research gaps
5. Problem Formulation
    - Sensor incompatibilities
    - Spatial and temporal differences
    - Detection and measurement differences
    - Research hypotheses
6. Our Project System Architecture
    - Data ingestion
    - Raw-data preservation
    - Common observation schema
    - Quality control
    - Observation opportunity
    - Matching and measurement modules
7. Proposed Harmonization Methodology
    - Baseline distance/time matching
    - Footprint-aware candidate matching
    - Many-to-many association
    - FRP observation-operator comparison
    - Common-grid activity analysis
    - Evidence and uncertainty
8. Evaluation and Experimental Design
    - Study-area selection
    - Baseline experiments
    - Matching validation
    - FRP evaluation
    - Observation-opportunity evaluation
    - Sensitivity analysis
    - Ablation study
    - Independent reference data
    - Reproducibility
9. Project Application
    - User personas and workflows
    - Unified hotspot explorer
    - Explainable matching
    - FRP comparison
    - Burning-activity calendar
    - Evidence and uncertainty report
    - Data export
10. Implementation and Software Engineering
    - Technology stack
    - Backend architecture
    - Frontend architecture
    - Database design
    - API contracts
    - Testing and deployment
    - GitHub repository structure
11. Results and Discussion
    - Experimental results
    - Comparison with baselines
    - Failure cases
    - Regional differences
    - Scientific interpretation
12. Limitations, Risks and Future Work
    - Data limitations
    - Algorithmic limitations
    - Scientific uncertainty
    - Multi-region generalization
    - Sentinel integration
    - ML/DL extensions
13. References and Appendices
    - Research papers
    - NASA documentation
    - Dataset specifications
    - GitHub repository reviews
    - GEE scripts
    - Experimental tables
    - Glossary and acronyms

# 1. PROJECT OVERVIEW

### Making Satellite Fire Observations More Meaningful

## 1.1 Welcome

Imagine that two satellites pass over the same forest.

The first satellite reports 3 fire hotspots. The second reports 12 hotspots.

Does this mean the number of fires increased four times?

Not necessarily.

The satellites may have different spatial resolutions. They may have observed the area at different times. One may have detected several smaller hotspots inside an area represented by a single pixel of the other. Clouds, observation coverage and sensor characteristics may also affect what each satellite reports.

This creates an important problem:

**How can we combine observations from different satellites without losing their original meaning or producing misleading conclusions?**

This is the problem our project aims to address.

Our project is a scientific data-processing and visualization framework designed to make MODIS and VIIRS active-fire observations more comparable, explainable and useful for understanding historical burning activity.

It will preserve the original satellite observations, investigate their spatial and temporal relationships, account for observation quality and coverage, and produce an interactive burning-activity calendar for selected geographical areas.

Our goal is not simply to put two satellite datasets on one map.

Our goal is to understand what the observations actually tell us.

---

## 1.2 Project at a Glance

| Project detail | Description |
| --- | --- |
| Project name | SKH |
| Research domain | Remote sensing and satellite-based fire monitoring |
| Main challenge | Harmonization of MODIS and VIIRS Hot Spots |
| Primary data sources | NASA MODIS and VIIRS active-fire products |
| Main objective | Improve comparability of satellite-observed burning activity |
| Main output | Interactive historical burning-activity calendar |
| Processing approach | Observation-aware, footprint-aware and sensor-aware analysis |
| Application | Interactive geospatial research and analysis platform |
| Intended users | Scientists, researchers, emergency responders and land managers |

### The central idea in one sentence

**Our Project transforms different satellite fire observations into a more consistent, explainable and uncertainty-aware representation of historical burning activity.**

---

## 1.3 Understanding the NASA Challenge

### What is NASA asking us to solve?

The NASA Space Apps Challenge problem, *Harmonization of MODIS and VIIRS Hot Spots*, focuses on combining historical active-fire observations from different satellite instruments.

The challenge calls for a web application that helps users explore:

- Where satellite fire hotspots have been detected.
- When burning activity is highest.
- How historical burning patterns change.
- Which periods show unusual burning activity.
- Which periods may require closer attention from researchers and fire-management users.

The application should allow users to select a geographical area and investigate its burning activity over time.

### Why is this challenging?

MODIS and VIIRS do not observe Earth in exactly the same way.

Consider the following simplified example:

| Characteristic | MODIS | VIIRS |
| --- | --- | --- |
| Instrument | Moderate Resolution Imaging Spectroradiometer | Visible Infrared Imaging Radiometer Suite |
| Active-fire product resolution | Approximately 1 km | 375 m |
| Satellite platforms | Terra and Aqua | Suomi-NPP, NOAA-20 and NOAA-21 |
| Pixel representation | Generally larger active-fire pixels | More detailed active-fire pixels |
| Observation time | Depends on platform and orbit | Depends on platform and orbit |

***Note:** These are nominal active-fire product resolutions, not guarantees that every ground footprint has exactly those dimensions.*

### A simple example

Suppose a large forest fire is observed by both instruments.

MODIS might represent the burning area with fewer, larger detected pixels, while VIIRS may report several smaller detected pixels.

Therefore:

- MODIS may report 2 detections.
- VIIRS may report 8 detections.
- Both may be observing related burning activity.

A direct comparison of the numbers would be misleading.

This is why harmonization is necessary.

---

## 1.4 The Satellites Behind Project

Before understanding our solution, every team member should know which satellites and instruments provide our data.

### MODIS — Moderate Resolution Imaging Spectroradiometer

MODIS is an instrument carried by two NASA satellites:

- **Terra:** Launched in December 1999.
- **Aqua:** Launched in May 2002.

MODIS provides observations of the Earth's atmosphere, land and oceans. Its active-fire products identify pixels with thermal characteristics consistent with active burning.

The relevant active-fire products are:

| Satellite | Product |
| --- | --- |
| Terra | MOD14 |
| Aqua | MYD14 |

### VIIRS — Visible Infrared Imaging Radiometer Suite

VIIRS is an instrument carried by several satellite platforms, including:

- Suomi-NPP.
- NOAA-20.
- NOAA-21.

Its 375-m active-fire product provides more spatial detail than the nominal 1-km MODIS active-fire product.

The relevant products are:

| Satellite | Product |
| --- | --- |
| Suomi-NPP | VNP14IMG |
| NOAA-20 | VJ114IMG |
| NOAA-21 | VJ214IMG |

### Why do we use both?

MODIS provides a long historical observation record, while VIIRS provides a more detailed active-fire product and additional satellite-platform observations.

Combining the two offers an opportunity to investigate long-term fire activity while accounting for differences in their observation systems.

**Remember:** MODIS and VIIRS are instrument families, while Terra, Aqua, Suomi-NPP, NOAA-20 and NOAA-21 are satellite platforms.

---

## 1.5 What Does Our project Actually Do?

Think of our project as a system that receives observations from different satellites, examines their quality and relationships, and creates information that people can interpret.

### Our processing journey

```
       SATELLITE OBSERVATIONS
                 |
          +------+------+
          |             |
        MODIS          VIIRS
          |             |
          +------+------+
                 |
                 v
       DATA STANDARDIZATION
                 |
                 v
       QUALITY CONTROL
                 |
                 v
      OBSERVATION OPPORTUNITY
                 |
                 v
    FOOTPRINT-AWARE MATCHING
                 |
                 v
      SENSOR MEASUREMENT
           COMPARISON
                 |
                 v
     HISTORICAL ACTIVITY
           ANALYSIS
                 |
                 v
       Our WEB APPLICATION
                 |
                 v
     BURNING-ACTIVITY CALENDAR
```

### What happens at each stage?

**1. Collect the observations**

Acquire active-fire records from MODIS and VIIRS products.

**2. Standardize the data**

Bring the observations into a common structure while keeping the original sensor-specific values.

**3. Check data quality**

Examine quality information, invalid values, missing information and product-specific flags.

**4. Understand observation opportunity**

Determine whether a satellite actually covered an area and whether its observation was suitable for interpreting fire activity.

**5. Find possible relationships**

Compare MODIS and VIIRS pixel footprints and observation times to identify potentially related detections.

**6. Compare measurements**

Investigate the differences between sensor measurements, including Fire Radiative Power.

**7. Generate historical information**

Produce spatial and temporal summaries that account for the available observations and their limitations.

**8. Display the results**

Allow users to explore the results through maps, comparisons, historical analytics and a burning-activity calendar.

---

## 1.6 Five Important Ideas Every Team Member Must Understand

These concepts form the scientific foundation of Our Project.

### 1. Hotspot Detection Is Not the Same as Counting Fires

A satellite hotspot represents a pixel that its active-fire algorithm has identified as having thermal characteristics consistent with active burning.

It does not necessarily represent one entire physical fire.

For example, a single large fire may produce several VIIRS hotspot detections. Multiple detections may also be related to one continuous burning episode.

Therefore:

**Number of satellite detections ≠ Number of physical fires.**

### 2. Different Satellites See Different Things

MODIS and VIIRS differ in their spatial resolution, observation geometry, acquisition time and detection characteristics.

Consequently, they may report different numbers of hotspots for the same geographical area.

These differences must be investigated rather than simply removed through an arbitrary mathematical conversion.

### 3. No Detection Does Not Always Mean No Fire

Imagine MODIS reports no hotspot in an area where VIIRS reports one.

There are several possible explanations:

- MODIS did not observe that area.
- MODIS observed it, but clouds or other conditions made the observation unusable.
- MODIS had a valid observation but did not detect a fire.
- The fire's thermal signal was not sufficient for MODIS's detection algorithm.

These situations are scientifically different.

Our Project will explicitly represent observation coverage and quality so that users can interpret such cases more responsibly.

### 4. A Hotspot Has a Ground Footprint

Satellite coordinates generally represent the location of the detected pixel, not the precise location or boundary of a flame.

A pixel represents an area on Earth's surface. Its actual footprint can vary according to the instrument and viewing geometry.

Therefore, comparing only latitude and longitude may not be sufficient.

Our Project will investigate the ground footprints of MODIS and VIIRS observations when creating cross-sensor candidate relationships.

### 5. FRP Is Not the Number of Fires

Fire Radiative Power (FRP) measures the rate at which a fire releases radiative energy.

Its unit is megawatts (MW).

FRP helps us understand the radiative intensity of burning at the observation time. It is different from both hotspot count and Fire Radiative Energy (FRE).

We must compare the original MODIS and VIIRS measurements carefully because the two instruments do not have identical measurement characteristics.

---

## 1.7 What Makes our Project Different?

A basic hotspot application might simply combine MODIS and VIIRS records and display them on a map.

Our Project aims to go further.

| Ordinary hotspot display | Our’s intended approach |
| --- | --- |
| Displays detections | Explains the source and quality of detections |
| Combines sensor records | Preserves sensor-specific observations |
| Compares hotspot coordinates | Investigates actual pixel footprints and acquisition times |
| Treats missing detections as empty locations | Checks observation coverage and usability |
| Shows possible matches | Explains why observations were associated |
| Displays FRP values | Separates raw measurements from adjusted comparisons |
| Shows historical detection counts | Produces coverage-aware activity summaries |
| Provides a map | Connects maps, evidence, comparisons and a historical activity calendar |

### Our central differentiator

**Our Project aims to explain why satellite observations agree or disagree, rather than simply combining them and hiding their differences.**

This is the principle that should guide every scientific and software-engineering decision we make.

---

## 1.8 Who Will Use Our Project?

The application is intended to serve different types of users.

| User | What they need from Our Project |
| --- | --- |
| Scientists | Reliable observations, comparisons and reproducible analyses |
| Remote-sensing researchers | Sensor-specific data, footprints, quality information and candidate associations |
| Emergency responders | Spatial and temporal information about detected burning activity |
| Fire managers | Historical patterns and periods of unusual activity |
| Land managers | Seasonal and regional burning-activity analysis |
| Students | A practical way to understand satellite fire monitoring and observation differences |

The application should make complex scientific information understandable without hiding the underlying evidence.

---

## 1.9 Project Objectives

The major objectives of Our Project are:

1. Integrate MODIS and VIIRS active-fire observations into a common, source-preserving data structure.
2. Retain original sensor measurements, product versions and quality information.
3. Identify whether each satellite had a usable observation opportunity.
4. Develop explainable footprint-aware spatial-temporal matching.
5. Investigate scientifically supported comparisons of MODIS and VIIRS FRP.
6. Generate coverage-aware historical burning-activity summaries.
7. Develop an interactive application for hotspot exploration and historical analysis.
8. Evaluate the proposed methodology using reproducible experiments and independent reference observations where suitable.

### What is outside our initial scope?

To keep the project achievable and scientifically focused, the initial version will not attempt to:

- Predict the exact location of future wildfires.
- Replace operational fire-detection and emergency-response systems.
- Automatically confirm every candidate group as one physical fire.
- Produce burned-area boundaries from active-fire observations alone.
- Apply unvalidated conversion formulas to FRP.
- Require deep learning or machine learning to perform basic sensor harmonization.

These may be future research directions, but they are not prerequisites for delivering the core project system.

---

## 1.10 Our Research Question

**Can an explainable, observation-aware framework that accounts for pixel footprints, acquisition-time differences, sensor-specific detection characteristics and observation conditions improve the comparability and interpretation of MODIS and VIIRS active-fire observations for historical regional burning-activity analysis?**

In simple terms, we want to investigate:

- Can we compare satellite observations more meaningfully?
- Can we identify possible relationships between their detections?
- Can we distinguish a genuine non-detection from a lack of usable observations?
- Can we produce more interpretable historical burning-activity information?

The answers must come from experiments and evidence, not assumptions.

---

## 1.11 Proposed Contributions

We aims to contribute the following:

| Proposed contribution | What we intend to develop |
| --- | --- |
| Common observation model | A standardized but source-preserving MODIS–VIIRS data structure |
| Observation-opportunity layer | A method for identifying coverage, usable observations and valid non-detections |
| Footprint-aware association | An explainable method for identifying possible cross-sensor relationships |
| Sensor-aware FRP comparison | A scientifically supported approach to comparing FRP measurements |
| Coverage-aware activity record | A common spatial and temporal representation of burning activity |
| Interactive research application | A platform for exploring observations, comparisons and historical trends |

These are proposed contributions. Their actual scientific value will be established through implementation, experimentation and evaluation.

---

## 1.12 How Will We Know That Our Project Is Successful?

A successful project should do more than display an attractive map.

We should be able to demonstrate that:

- Real MODIS and VIIRS data can be processed reproducibly.
- Original observations and their source information are preserved.
- Product-specific quality information is interpreted correctly.
- Valid observation opportunities can be distinguished from missing or unusable observations.
- Footprint-aware matching produces explainable candidate relationships.
- Ambiguous and unmatched observations are retained.
- FRP comparisons are presented without unsupported conversions.
- Historical summaries clearly communicate their data coverage and limitations.
- Users can inspect the evidence behind a displayed result.

These are our project acceptance goals. They are not claims that every capability has already been scientifically validated.

---

## 1.13 Shared Vocabulary: A Quick Reference for the Team

| Term | Meaning |
| --- | --- |
| Remote sensing | Collecting information about an object or area without physically contacting it |
| Active fire | Burning activity identified by a satellite's fire-detection algorithm |
| Hotspot | A pixel reported as having thermal characteristics consistent with active fire |
| MODIS | Moderate Resolution Imaging Spectroradiometer |
| VIIRS | Visible Infrared Imaging Radiometer Suite |
| Pixel | A sampling unit representing an area in a satellite observation |
| Footprint | The actual ground area represented by a satellite pixel |
| Scan | Direction across the satellite's viewing swath |
| Track | Direction along the satellite's movement |
| Acquisition time | The time the satellite observed the location |
| Confidence | Product-specific information about a fire detection |
| Quality flag | Information describing the quality or condition of an observation |
| FRP | Fire Radiative Power, expressed in megawatts |
| FRE | Fire Radiative Energy, integrated over time |
| Harmonization | Making different datasets more comparable while retaining their important characteristics |
| Provenance | Information describing where data came from and how they were processed |
| Observation opportunity | Evidence that a sensor covered an area under conditions suitable for observation |
| Candidate match | A possible relationship between two satellite observations |
| Event group | A group of observations inferred to represent related burning activity |

---

## 1.14 What Every Team Member Should Remember

Before proceeding to the technical and scientific chapters, every member should understand these seven points:

1. Project is about comparing and understanding satellite active-fire observations, not simply counting hotspots.
2. MODIS and VIIRS observe Earth differently, so their records cannot be combined blindly.
3. Original observations must always be preserved.
4. No detection does not automatically mean no fire.
5. Pixel footprints and acquisition times matter when comparing observations.
6. A possible match is not proof of a single physical fire.
7. Every derived result should be explainable, reproducible and accompanied by its limitations.

### Our guiding principle

**Do not hide the differences between satellites. Understand them, measure them and explain them.**

That is the foundation of Our Project.

# 2. SCIENTIFIC FOUNDATIONS

## Understanding the Science Behind Satellite-Based Fire Monitoring

Before developing a system that compares MODIS and VIIRS observations, it is important to understand how these satellite instruments collect information and how their fire-detection products are generated.

This chapter introduces the scientific concepts required to understand the project's data sources and processing methodology. It covers remote sensing, active-fire and burned-area products, the MODIS and VIIRS instruments, their satellite platforms, pixel geometry and the three important fire-related measurements: Brightness Temperature, Fire Radiative Power and Fire Radiative Energy.

---

## 2.1 Remote Sensing Fundamentals

### 2.1.1 What Is Remote Sensing?

Remote sensing is the science of collecting information about an object or geographical area without physically contacting it.

Instead of visiting a forest to measure its temperature, vegetation or burning activity, scientists can use instruments carried by satellites to observe the Earth from space.

These instruments detect electromagnetic radiation coming from or reflected by the Earth's surface.

For example:

- Cameras collect visible light to produce images.
- Infrared sensors measure radiation that helps identify temperature-related characteristics.
- Microwave instruments can provide information about Earth's surface and atmosphere under conditions where optical observations may be limited.

**Simple example:** When we look at a burning forest from the ground, we can see flames and smoke. A satellite does not need to see the flame like a human eye. It measures radiation and uses scientific algorithms to identify thermal signals consistent with active burning.

### 2.1.2 Understanding Electromagnetic Radiation

Electromagnetic radiation is energy that travels through space in the form of waves.

Different types of radiation have different wavelengths and frequencies. Together, they form the electromagnetic spectrum.

The main regions relevant to understanding satellite observations include:

| Region | General application in Earth observation |
| --- | --- |
| Visible | Imaging land, water, clouds and vegetation |
| Near-infrared (NIR) | Studying vegetation and surface characteristics |
| Shortwave infrared (SWIR) | Studying moisture, burn-related surface changes and other surface properties |
| Mid-infrared (MIR) | Detecting thermal anomalies and active-fire signals |
| Thermal infrared (TIR) | Measuring emitted thermal radiation and temperature-related information |

A wavelength is the distance between two successive points on a wave, usually expressed in micrometres (µm) for these satellite instruments.

Different materials and temperatures interact with electromagnetic radiation differently. This allows satellites to collect information that cannot be obtained from an ordinary photograph.

### 2.1.3 How Do Satellites Collect This Information?

Satellite instruments measure electromagnetic radiation in selected wavelength ranges called **spectral bands**.

A spectral band is simply a particular range of wavelengths that an instrument can measure.

Imagine looking at a forest through different filters:

- One filter helps show vegetation.
- Another makes water and clouds easier to distinguish.
- Another helps identify unusually hot areas.

Satellite instruments do something similar, but they measure radiation numerically rather than simply producing photographs.

For active-fire monitoring, the thermal signal is especially important because burning areas emit strong thermal radiation.

### 2.1.4 Passive and Active Remote Sensing

Remote-sensing instruments can be divided into two broad categories.

**A. Passive remote sensing**

Passive instruments measure naturally available electromagnetic radiation. This may be sunlight reflected from the Earth's surface or thermal radiation emitted by the Earth.

Examples include:

- MODIS
- VIIRS
- Optical satellite cameras
- Thermal infrared radiometers

MODIS and VIIRS are passive instruments. They do not transmit a beam towards a forest to detect a fire. They measure naturally available radiation.

**B. Active remote sensing**

Active instruments transmit their own energy towards an object and measure the returning signal.

Examples include:

- RADAR
- LiDAR

A radar instrument sends microwave signals and measures the returned energy. A LiDAR instrument sends laser pulses and measures the reflected signal.

| Passive sensing | Active sensing |
| --- | --- |
| Measures naturally available radiation | Sends its own energy |
| Depends on reflected or emitted energy | Measures returned transmitted energy |
| MODIS and VIIRS | RADAR and LiDAR |

### 2.1.5 How Does Remote Sensing Help Detect Fire?

A fire is generally much hotter than the surrounding vegetation, soil and other background surfaces.

Because of this temperature difference, the burning area can produce a distinctive thermal signal.

A simplified process is:

```
       FIRE ON EARTH
             |
             v
    EMITS THERMAL RADIATION
             |
             v
    RADIATION TRAVELS THROUGH
        THE ATMOSPHERE
             |
             v
     SATELLITE SENSOR MEASURES
       THE RECEIVED RADIANCE
             |
             v
       DATA PROCESSING
             |
             v
    FIRE-DETECTION ALGORITHM
             |
             v
     ACTIVE-FIRE CLASSIFICATION
```

However, detecting fire is not as simple as identifying the hottest pixel.

The algorithm must also consider:

- The temperature of neighbouring pixels.
- Background surface conditions.
- Cloud contamination.
- Sunlight-related effects.
- Water and other surface characteristics.
- Sensor-specific limitations.

This is why MODIS and VIIRS use specialised active-fire detection algorithms.

### 2.1.6 What Is Radiance?

Radiance is a measurement of the electromagnetic energy arriving from a particular direction within a particular wavelength range.

In simple terms, it tells the sensor how much radiation it receives from the observed area.

Satellite instruments measure radiance. Scientific processing then derives other quantities, including brightness temperature and fire-related measurements.

It is important to remember:

**The satellite does not directly measure the number of physical fires or the exact temperature of every flame. It measures radiation and uses algorithms to interpret it.**

### Why this matters for our project

Our project relies on thermal information measured by MODIS and VIIRS.

Understanding remote sensing helps us recognise that the hotspot records are algorithm-derived observations, not direct photographs of individual flames.

It also explains why differences in spectral bands, viewing geometry, spatial resolution and atmospheric conditions can affect the resulting data.

---

## 2.2 Active-Fire Versus Burned-Area Products

One of the most important distinctions in satellite fire monitoring is the difference between detecting a fire while it is burning and identifying the land that has already been affected by fire.

These are two different remote-sensing objectives.

### 2.2.1 What Is an Active-Fire Product?

An active-fire product identifies locations where satellite observations contain thermal signals classified as active burning at the time of the satellite observation.

In simple terms:

**Active-fire products tell us where the satellite detected active burning during an observation.**

For example:

A satellite passes over a forest at 1:30 PM and identifies an area with thermal characteristics consistent with active burning.

That observation can be included in an active-fire product.

Important characteristics:

- It represents an observation at a particular time.
- It identifies fire-related thermal anomalies.
- It usually provides a location associated with a detected pixel.
- It may contain confidence, quality and FRP information.
- It does not automatically provide the complete boundary of the fire.

Examples of relevant active-fire products:

| Instrument | Active-fire product |
| --- | --- |
| Terra MODIS | MOD14 |
| Aqua MODIS | MYD14 |
| Suomi-NPP VIIRS | VNP14IMG |
| NOAA-20 VIIRS | VJ114IMG |
| NOAA-21 VIIRS | VJ214IMG |

### 2.2.2 What Is a Burned-Area Product?

A burned-area product identifies land surfaces that have been affected by fire.

After a fire passes through a forest, the surface may undergo changes in vegetation, reflectance, colour and other physical properties.

Satellite instruments can examine these changes over time to identify the approximate area that has burned.

In simple terms:

**Burned-area products tell us where the land appears to have been affected by a previous fire.**

For example:

A forest fire occurs on Monday. After the fire, the affected vegetation and surface characteristics change. Satellite observations from subsequent days can help identify the burned area.

The burned-area product may estimate the approximate date of burning and identify the affected land pixels.

An important example is the MODIS Collection 6.1 `MCD64A1` product, which provides monthly global burned-area information on a 500-m grid.

### 2.2.3 Active Fire and Burned Area: A Timeline

Imagine a forest fire that begins on Monday and is extinguished on Thursday.

```
MONDAY             TUESDAY             WEDNESDAY          THURSDAY
   |                   |                    |                 |
   v                   v                    v                 v

 Fire begins       Fire continues       Fire continues    Fire ends
   |                   |                    |                 |
   +-------------------+--------------------+-----------------+
                         |
                         v
                ACTIVE-FIRE OBSERVATIONS
              Detect burning during overpasses

 AFTER THE FIRE
        |
        v
 Surface reflectance changes
        |
        v
 BURNED-AREA MAPPING
        |
        v
 Approximate burned area and burn date
```

### 2.2.4 Key Differences

| Characteristic | Active-fire product | Burned-area product |
| --- | --- | --- |
| Main purpose | Detect active burning | Map land affected by fire |
| What it identifies | Thermal anomalies classified as fire | Changes associated with burned land |
| Observation meaning | Burning at observation time | Evidence of previous burning |
| Temporal behaviour | Snapshot during satellite overpass | Usually derived from observations across a period |
| Typical output | Fire pixels, location, confidence and FRP | Burn date, burned pixels and quality information |
| Example product | MOD14 / VNP14IMG | MCD64A1 |

### 2.2.5 Why Must We Distinguish Them?

Suppose a user wants to know when a forest was actively burning.

A burned-area map may show where the forest was affected, but it does not provide the same information as an active-fire observation.

Similarly, an active-fire hotspot map does not necessarily show the entire area affected by the fire.

The two products answer different questions and should not be used interchangeably.

### Relevance to our project

Our primary focus is the harmonization of active-fire observations from MODIS and VIIRS.

Therefore, active-fire products will form the main scientific input.

Burned-area products can be useful as supporting information for historical analysis or independent contextual checks, but they should not be confused with active-fire detections.

---

## 2.3 MODIS Instrument and Active-Fire Algorithm

### 2.3.1 What Is MODIS?

MODIS stands for **Moderate Resolution Imaging Spectroradiometer**.

It is a multispectral instrument developed for observing the Earth's land, oceans and atmosphere.

Two MODIS instruments were launched:

- One aboard Terra.
- One aboard Aqua.

MODIS measures electromagnetic radiation through 36 spectral bands covering visible, near-infrared and infrared wavelengths.

These observations are used to generate various Earth-observation products, including:

- Vegetation indices.
- Land-surface temperature.
- Cloud information.
- Ocean properties.
- Snow and ice information.
- Active-fire observations.
- Burned-area products.

### 2.3.2 MODIS Spatial Resolution

MODIS has different spatial resolutions depending on the spectral band.

| MODIS band group | Nominal spatial resolution |
| --- | --- |
| Bands 1–2 | 250 m |
| Bands 3–7 | 500 m |
| Bands 8–36 | 1 km |

An important distinction for our project is that the standard MODIS active-fire products use approximately 1-km fire-pixel observations.

We should not assume that MODIS active-fire observations have 250-m resolution just because some MODIS bands have that resolution.

### 2.3.3 Understanding MODIS Fire Detection

MODIS identifies active-fire pixels primarily by examining thermal radiation.

The active-fire algorithm uses information from thermal infrared bands, particularly:

- Band 21/22: approximately 4 µm.
- Band 31: approximately 11 µm.
- Band 32: approximately 12 µm.

Daytime observations can also use visible and near-infrared reflectance information to help distinguish fire signals from other surface features and false alarms.

Why are these measurements useful?

An actively burning area can produce a stronger mid-infrared thermal signal than the surrounding background.

The algorithm investigates this difference rather than simply looking for the hottest point in the image.

### 2.3.4 How Does the MODIS Active-Fire Algorithm Work?

MODIS uses a contextual fire-detection algorithm.

The word contextual means that the algorithm examines a suspected fire pixel in relation to its surrounding environment.

Imagine one pixel in a large forest.

Its thermal signal is compared with the expected thermal signal of neighbouring pixels.

```
       SURROUNDING PIXELS
       +---+---+---+---+---+
       |   |   |   |   |   |
       +---+---+---+---+---+
       |   |   |   |   |   |
       +---+---+---+---+---+
       |   |   | F |   |   |
       +---+---+---+---+---+
       |   |   |   |   |   |
       +---+---+---+---+---+
       |   |   |   |   |   |
       +---+---+---+---+---+

                  F
            Suspected fire pixel
```

The algorithm follows a simplified sequence:

**Step 1 — Examine the thermal signal**

The algorithm evaluates the radiance and brightness-temperature information from relevant thermal bands.

**Step 2 — Estimate the surrounding background**

It examines valid neighbouring pixels to estimate the expected background signal.

**Step 3 — Compare the suspected pixel with the background**

A pixel may be classified as a potential fire when its thermal signal is sufficiently different from the surrounding background and satisfies the relevant detection tests.

**Step 4 — Apply additional tests**

The algorithm considers conditions that can produce misleading thermal signals, including:

- Clouds.
- Sun glint.
- Bright surfaces.
- Water and coastal effects.
- Other unusual thermal conditions.

**Step 5 — Assign a classification**

The algorithm assigns a classification to the pixel based on the available evidence.

The output can distinguish fire, non-fire, cloud, missing data and unknown conditions, although the product's exact mask encoding must be interpreted using its official guide.

### 2.3.5 What Does MODIS Produce?

The MODIS active-fire product contains more than just the latitude and longitude of a hotspot.

Depending on the product and collection, the data can include:

| Information | Purpose |
| --- | --- |
| Fire mask | Classification of pixels |
| Latitude and longitude | Location of detected fire pixels |
| Acquisition time | Time associated with the observation |
| Brightness temperature | Thermal information from relevant bands |
| FRP | Retrieved Fire Radiative Power |
| Confidence | Information about the fire detection |
| Quality information | Information about the quality and condition of the observation |
| Scan and track | Information related to pixel dimensions |

### 2.3.6 MODIS Active-Fire Products

| Platform | Product identifier | Product description |
| --- | --- | --- |
| Terra | MOD14 | Level-2 active-fire swath |
| Aqua | MYD14 | Level-2 active-fire swath |
| Terra | MOD14A1 | Daily Level-3 active-fire product |
| Aqua | MYD14A1 | Daily Level-3 active-fire product |

For detailed observation matching, Level-2 swath data are particularly important because they retain individual geolocated observations and pixel classifications.

### Why this matters for our project

MODIS provides a long historical active-fire record.

Understanding its contextual algorithm is essential because a MODIS detection depends not only on the thermal signal of a pixel but also on the surrounding background, observation conditions and algorithmic tests.

The original confidence, quality and measurement information must therefore remain available during harmonization.

---

## 2.4 VIIRS Instrument and Active-Fire Algorithm

### 2.4.1 What Is VIIRS?

VIIRS stands for **Visible Infrared Imaging Radiometer Suite**.

It is a multispectral imaging instrument carried by satellites in the Joint Polar Satellite System and related satellite missions.

VIIRS observes the Earth's land, atmosphere and oceans using visible and infrared measurements.

For active-fire monitoring, one of its most important advantages is the availability of a 375-m active-fire product.

The 375-m product provides more spatial detail than the nominal 1-km MODIS active-fire product.

### 2.4.2 Understanding VIIRS Spectral Bands

VIIRS contains different groups of spectral bands.

For active-fire applications, the 375-m I-band channels are especially important.

| Channel | Approximate wavelength range | Main relevance |
| --- | --- | --- |
| I1 | 0.60–0.68 µm | Cloud and surface classification |
| I2 | 0.846–0.885 µm | Cloud and surface classification |
| I3 | 1.58–1.64 µm | Surface and water classification |
| I4 | 3.55–3.93 µm | Active-fire detection |
| I5 | 10.5–12.4 µm | Active-fire detection and cloud-related tests |
| M13 | 3.973–4.128 µm | Additional thermal information and FRP retrieval |

I1–I5 are nominally 375-m bands at nadir. M13 is a 750-m moderate-resolution band.

These channels provide different information used by the VIIRS active-fire algorithm.

### 2.4.3 Understanding the VIIRS 375-m Active-Fire Product

The VIIRS 375-m active-fire algorithm builds on the scientific and algorithmic experience of the MODIS fire-detection system.

However, the VIIRS product is not simply a copy of MODIS.

It uses the higher spatial resolution I-band data and includes additional processing considerations to account for the particular characteristics of VIIRS.

For example:

- Differences in spectral response.
- Different spatial resolution.
- Pixel saturation behaviour.
- Geolocation and quality information.
- Specific detection tests.

### 2.4.4 How Does the VIIRS Active-Fire Algorithm Work?

The algorithm uses a combination of fixed and contextual tests for daytime and nighttime observations.

A simplified explanation is:

**Step 1 — Receive VIIRS sensor measurements**

The processing system receives calibrated observations and relevant geolocation and quality information.

**Step 2 — Examine thermal information**

The I4 and I5 channels provide important thermal information used in active-fire detection.

**Step 3 — Identify potential fire pixels**

The algorithm examines thermal signals and identifies pixels that may contain active burning.

**Step 4 — Compare the pixel with its background**

The system uses surrounding background information and relevant statistical tests to distinguish potential fire signals from normal surface conditions.

**Step 5 — Apply additional detection and quality tests**

The algorithm accounts for cloud, water, sun-glint and other observation conditions, along with the unique characteristics of the VIIRS measurements.

**Step 6 — Assign fire-mask classes and related information**

The product provides a two-dimensional fire mask, algorithm quality information and additional attributes for detected fire pixels.

### 2.4.5 Understanding the VIIRS Fire Mask

The VIIRS fire mask is particularly useful for understanding the observation conditions.

The Collection 2 product uses multiple classes rather than a simple fire/no-fire classification.

Its important categories include:

| Class | General meaning |
| --- | --- |
| Not processed | Pixel was not processed |
| Bow-tie deletion | Pixel removed by bow-tie handling |
| Sun glint | Observation affected by sun glint |
| Water | Water pixel |
| Cloud | Cloud classification |
| Land | Land classification without a fire detection |
| Unclassified | Pixel could not be assigned to a more specific class |
| Low confidence fire | Fire detection with low confidence |
| Nominal confidence fire | Fire detection with nominal confidence |
| High confidence fire | Fire detection with high confidence |

The exact numeric class values and QA decoding rules must be taken from the official product guide for the collection being processed.

**Important:** A land-class pixel must not automatically be interpreted as a scientifically valid non-detection without checking the associated algorithm QA and observation conditions.

### 2.4.6 What Information Does the VIIRS Product Provide?

The VIIRS 375-m Level-2 active-fire product includes information such as:

| Field | Meaning |
| --- | --- |
| `fire mask` | Two-dimensional pixel classification |
| `FP_line` | Line position of a detected fire pixel within the granule |
| `FP_sample` | Sample position of a detected fire pixel |
| `FP_latitude` | Latitude of the detected fire pixel |
| `FP_longitude` | Longitude of the detected fire pixel |
| `FP_T4` | I4 brightness temperature |
| `FP_T5` | I5 brightness temperature |
| `FP_power` | Fire Radiative Power |
| `FP_MeanT4` | Background I4 brightness temperature |
| `FP_MeanT5` | Background I5 brightness temperature |
| `FP_AdjCloud` | Number of adjacent cloud pixels |

The product also provides algorithm quality information and other attributes useful for understanding the detection.

### 2.4.7 375-m Versus 750-m VIIRS Fire Products

VIIRS has both 375-m and 750-m active-fire product families.

| Characteristic | 375-m VIIRS product | 750-m VIIRS product |
| --- | --- | --- |
| Main input bands | I1–I5, with M13 | M-band channels |
| Spatial detail | Higher | Coarser |
| Fire mapping | More detailed | Less detailed |
| Main advantage | Better response to relatively small fires and improved mapping of large fire perimeters | Greater continuity with the nominal 1-km MODIS fire product |
| Example S-NPP product | VNP14IMG | VNP14 |

Our primary VIIRS product for detailed fire-pixel analysis is the 375-m product.

### Why this matters for our project

The VIIRS 375-m product can identify more spatially detailed fire patterns than the nominal 1-km MODIS active-fire product.

This creates an important harmonization challenge: several VIIRS fire pixels may correspond spatially to one larger MODIS fire pixel.

The VIIRS fire mask, quality information, pixel indices and thermal attributes are therefore valuable inputs for footprint-aware matching and observation-opportunity analysis.

---

## 2.5 Terra, Aqua, Suomi-NPP, NOAA-20 and NOAA-21

The names MODIS and VIIRS refer to instruments. Terra, Aqua, Suomi-NPP, NOAA-20 and NOAA-21 refer to satellite platforms.

This distinction is important because the same instrument family can be carried by multiple satellites.

### 2.5.1 Terra

Terra is a NASA Earth-observation satellite launched in December 1999.

It carries the MODIS instrument.

Important characteristics:

- Instrument: MODIS.
- Launch: December 1999.
- Nominal daytime equatorial crossing: approximately 10:30 AM local solar time.
- Crossing direction: descending.
- Active-fire product: MOD14.

Terra provides an important part of the historical MODIS fire record.

### 2.5.2 Aqua

Aqua is a NASA Earth-observation satellite launched in May 2002.

It also carries MODIS.

Important characteristics:

- Instrument: MODIS.
- Launch: May 2002.
- Nominal daytime equatorial crossing: approximately 1:30 PM local solar time.
- Crossing direction: ascending.
- Active-fire product: MYD14.

Terra and Aqua observe the Earth at different times, allowing more opportunities to monitor changing environmental conditions.

### 2.5.3 Suomi-NPP

Suomi-NPP stands for Suomi National Polar-orbiting Partnership.

It was launched on 28 October 2011 and carries the VIIRS instrument.

Important characteristics:

- Instrument: VIIRS.
- Launch: October 2011.
- First VIIRS active fires recorded: January 2012.
- 375-m active-fire product: VNP14IMG.

It provides the earliest part of the VIIRS 375-m active-fire record used in our project.

### 2.5.4 NOAA-20

NOAA-20, previously designated JPSS-1, was launched on 18 November 2017.

It carries VIIRS along with other environmental-monitoring instruments.

Important characteristics:

- Instrument: VIIRS.
- Launch: November 2017.
- Active-fire product: VJ114IMG.
- Operates in the afternoon polar-orbiting satellite system.

NOAA-20 provides additional observations and extends the VIIRS historical record.

### 2.5.5 NOAA-21

NOAA-21, previously designated JPSS-2, was launched on 10 November 2022.

It carries the VIIRS instrument and extends the JPSS observation capability.

Important characteristics:

- Instrument: VIIRS.
- Launch: November 2022.
- Active-fire product: VJ214IMG.

NOAA-21 joins NOAA-20 and Suomi-NPP in providing additional observations of the Earth.

### 2.5.6 Satellite Comparison

| Satellite | Instrument | Launch | Relevant active-fire product |
| --- | --- | --- | --- |
| Terra | MODIS | December 1999 | MOD14 |
| Aqua | MODIS | May 2002 | MYD14 |
| Suomi-NPP | VIIRS | October 2011 | VNP14IMG |
| NOAA-20 | VIIRS | November 2017 | VJ114IMG |
| NOAA-21 | VIIRS | November 2022 | VJ214IMG |

### 2.5.7 Why Do Observation Times Matter?

The satellites do not all observe a location at exactly the same time.

Terra and Aqua have different nominal local equatorial crossing times. VIIRS platforms also operate in an afternoon polar-orbiting constellation.

A fire can change significantly between two satellite observations.

For example:

- One satellite observes a fire when its burning activity is relatively low.
- Another satellite observes the same location later, when burning has intensified.
- A third satellite may observe it after some of the fire has been extinguished.

This is an example of diurnal variation: changes in fire behaviour over the course of a day.

Therefore, two different FRP values do not automatically indicate that the sensors disagree. They may be measuring different conditions at different times.

**Important:** Equatorial crossing times are nominal reference times, not the exact acquisition time of every pixel. Actual acquisition timestamps must be used in scientific comparisons.

### 2.5.8 Orbit and Observation Continuity

The MODIS and VIIRS satellites are in near-polar, sun-synchronous orbits.

A sun-synchronous orbit allows a satellite to observe locations at approximately consistent local solar times as it passes over the Earth.

The JPSS constellation also provides additional temporal sampling. NOAA-21 flies approximately 50 minutes ahead of NOAA-20, with Suomi-NPP between them in the constellation described by NOAA.

This additional sampling is valuable for monitoring environmental conditions, but it does not make all observations simultaneous.

### Why this matters for our project

The historical record is built from different satellite platforms and different observation periods.

Our analysis must therefore record:

- Which satellite collected the observation.
- Which instrument produced the measurement.
- The exact acquisition time.
- The product and processing version.
- The observation geometry and available quality information.

We must never compare measurements using only the date while ignoring their actual acquisition times.

---

## 2.6 Pixel Geometry, Scan and Track

### 2.6.1 What Is a Pixel in Satellite Remote Sensing?

A pixel is a sampling unit representing an area on the Earth's surface in a satellite observation.

When a satellite instrument measures radiation, the instrument associates the measurement with a particular ground area.

That ground area is called the **pixel footprint**.

For example:

- The nominal MODIS active-fire product uses approximately 1-km pixels.
- The VIIRS 375-m active-fire product uses nominal 375-m I-band pixels at nadir.

However, a pixel does not necessarily represent a perfect square with the same dimensions everywhere.

Its actual ground footprint depends on instrument characteristics and viewing geometry.

### 2.6.2 What Is Nadir?

Nadir is the point on the Earth's surface directly below the satellite instrument.

When the instrument looks close to nadir, it observes the surface from a relatively direct angle.

As the instrument looks farther away from nadir, it observes the ground at an increasingly oblique angle.

This changes the ground area represented by an individual observation.

### 2.6.3 What Is Scan?

Scan refers to the direction across the satellite's viewing swath.

A cross-track scanning instrument collects observations by looking across the satellite's direction of travel.

Imagine the satellite travelling forward while its sensor scans from one side to the other.

```
             SATELLITE
                 |
                 v
        DIRECTION OF TRAVEL
              TRACK
                 |
                 v

       <------------------->
            SCAN DIRECTION

       =================================
              EARTH'S SURFACE
```

Scan is the across-track direction.

### 2.6.4 What Is Track?

Track refers to the direction along the satellite's movement.

As the satellite travels forward, it collects successive scan lines. These lines form the observed swath.

Track is therefore the along-track direction.

### 2.6.5 Scan and Track Together

Scan and track describe two different dimensions of an observed pixel footprint.

```
                 TRACK
                   |
                   |
                   v
              +---------+
              |         |
              |  PIXEL  |
              |         |
              +---------+
                 <--->
                  SCAN
```

- Scan: across the satellite's viewing direction.
- Track: along the satellite's direction of travel.

Both dimensions are important when estimating the actual ground footprint of an observation.

### 2.6.6 Why Do Pixel Footprints Change?

An instrument does not always look straight down at the Earth's surface.

Near nadir, the ground projection of a pixel is relatively small. Away from nadir, the viewing angle becomes more oblique and the projected ground footprint changes in size and shape.

This effect is particularly important for cross-track scanning sensors.

A related phenomenon is called the **bow-tie effect**. It occurs because neighbouring scan observations can overlap in certain parts of the swath, producing redundant or geometrically distorted sampling. Product processing may remove some affected pixels through bow-tie deletion.

The geometry and extent of these effects differ between instruments.

### 2.6.7 Why Is the Hotspot Coordinate Not Enough?

Suppose two fire detections have coordinates that are close together.

Can we immediately conclude that the pixels represent the same ground area?

No.

Their pixel footprints may be different in size, shape and orientation.

A centre coordinate provides a useful location reference, but it does not describe the complete area represented by the pixel.

Similarly, a map may display a circular marker around a hotspot for visual convenience. That circle is not automatically the actual satellite pixel footprint.

### 2.6.8 Pixel Geometry and Our Matching Method

The actual observed area is important when comparing MODIS and VIIRS detections.

Our project should therefore consider:

1. Pixel-centre coordinates.
2. Pixel footprint geometry.
3. Scan and track dimensions where available.
4. The location of the observation within the swath.
5. The acquisition time.
6. Geolocation uncertainty and product limitations.

Where actual pixel corner coordinates are available, they should be preferred for constructing footprints.

Where they are unavailable, a documented approximation may be used. A simple circular buffer should not be described as the true pixel geometry.

A useful measurement for comparing two pixel footprints is Intersection over Union (IoU):

**IoU = Area of intersection / Area of union**

A higher IoU indicates greater overlap between the two footprint polygons.

However, IoU must be interpreted carefully when one footprint is much larger than the other.

### Why this matters for our project

Footprint geometry is one of the scientific foundations of cross-sensor matching.

A MODIS pixel may overlap several VIIRS pixels. Comparing only their centre coordinates can miss this spatial relationship.

By using footprint information, the matching process can better represent the actual areas observed by the two instruments.

---

## 2.7 Fire Radiative Power, Fire Radiative Energy and Brightness Temperature

These three measurements are closely related to satellite fire monitoring, but they describe different physical quantities.

They must not be used interchangeably.

### 2.7.1 Brightness Temperature (BT)

Brightness Temperature is the temperature of a theoretical blackbody that would emit the same amount of radiation as the measured signal in a particular wavelength band.

In simple terms, it is a temperature-equivalent representation of the radiation measured by the satellite.

It is commonly expressed in Kelvin (K).

Why is it useful?

Burning areas can produce strong thermal signals, particularly in mid-infrared wavelengths.

The satellite algorithm can examine the brightness-temperature difference between a suspected fire pixel and its surrounding background.

For example:

- A normal forest pixel may have a relatively low mid-infrared brightness temperature.
- A pixel containing active burning may have a much stronger mid-infrared thermal signal.
- The detection algorithm investigates whether the difference is consistent with an active-fire observation.

### Is Brightness Temperature the Actual Flame Temperature?

No.

This is a very important distinction.

Imagine that a satellite observes a 375-m pixel containing:

- A small hot fire.
- Trees.
- Soil.
- Other surrounding surfaces.

The sensor measures the combined radiation received from the pixel.

The resulting brightness temperature is therefore not necessarily the actual temperature of the flame.

It is a channel-specific equivalent temperature derived from the measured radiance.

**Remember: Brightness temperature is not automatically the physical temperature of the fire.**

### 2.7.2 Fire Radiative Power (FRP)

Fire Radiative Power measures the rate at which a fire releases radiant energy.

It is generally expressed in megawatts (MW).

In simple terms:

**FRP tells us how much radiative power is being released by the detected burning activity at the observation time.**

Think of it like this:

A 100-watt bulb releases energy at a rate of 100 joules per second.

Similarly, FRP represents a rate of radiative-energy release, although fire radiative power is measured in megawatts.

FRP is useful because it is related to the rate of combustion and can support the estimation of biomass-burning emissions under appropriate scientific assumptions.

### How Is FRP Used in Satellite Fire Products?

Active-fire algorithms use information from the measured radiance and relevant background conditions to retrieve FRP.

The product may report an FRP value for a detected fire pixel.

For example:

| Satellite observation | Retrieved FRP |
| --- | --- |
| MODIS pixel A | 25 MW |
| VIIRS pixel B | 40 MW |

These measurements should not automatically be interpreted as evidence that the VIIRS-observed fire was physically more intense.

Possible reasons for the difference include:

- Different observation times.
- Different pixel sizes.
- Different viewing geometry.
- Different sensor spectral characteristics.
- Different detection sensitivity.
- Atmospheric effects and background conditions.

Another important point is that an FRP value reported for a satellite pixel may represent the total retrieved radiative power associated with one or more burning sources within that pixel. It is not necessarily the radiative power of one individually resolved physical fire.

### 2.7.3 Fire Radiative Energy (FRE)

Fire Radiative Energy measures the total radiative energy released over a period of time.

Unlike FRP, which represents a rate, FRE represents accumulated energy.

It is generally expressed in megajoules (MJ).

FRE is obtained by integrating FRP over time:

FRE = Integral of FRP(t) over the selected time interval

For discrete observations with sufficiently appropriate temporal sampling, an approximation can be written as:

FRE ≈ Sum of [FRP at time i × time interval]

A more accurate numerical approximation under linear interpolation between successive measurements is:

FRE ≈ Σ [(FRPᵢ + FRPᵢ₊₁) / 2] × (tᵢ₊₁ − tᵢ)

Because 1 MW equals 1 MJ per second, FRP multiplied by a time interval in seconds produces energy in megajoules.

### Simple Example: FRP Versus FRE

Imagine a fire releases a constant 10 MW of radiative power for 60 seconds.

Its radiated energy over that period would be:

FRE = 10 MW × 60 seconds

FRE = 600 MJ

The example assumes a constant FRP for the full minute.

In real satellite observations, FRP changes over time, and satellites do not continuously observe every fire. Therefore, reliable FRE estimation requires appropriate temporal sampling, interpolation or modelling assumptions.

It is not scientifically valid to calculate a fire's total FRE simply by adding a few irregular MODIS and VIIRS snapshots without accounting for temporal gaps and repeated observations.

### 2.7.4 Comparing BT, FRP and FRE

| Measurement | Full form | What it describes | Unit |
| --- | --- | --- | --- |
| BT | Brightness Temperature | Equivalent temperature associated with measured spectral radiance | Kelvin (K) |
| FRP | Fire Radiative Power | Rate of radiative-energy release | Megawatts (MW) |
| FRE | Fire Radiative Energy | Radiative energy accumulated over time | Megajoules (MJ) |

### 2.7.5 How Are They Related?

The three concepts can be understood through the following simplified sequence:

```
       THERMAL RADIATION
               |
               v
       SATELLITE MEASURES
          THE RADIANCE
               |
               v
       BRIGHTNESS TEMPERATURE
               |
               v
       FIRE-DETECTION AND
        FRP RETRIEVAL
               |
               v
        FIRE RADIATIVE POWER
               |
               v
       INTEGRATE FRP OVER TIME
               |
               v
       FIRE RADIATIVE ENERGY
```

This diagram is a conceptual explanation, not a complete description of the mathematical retrieval algorithms. FRP is derived from radiometric information through a product-specific retrieval, while BT and FRP are related but distinct measurements.

### Why this matters for our project

FRP is an important measurement for understanding fire-related activity beyond simply counting hotspots.

However, raw MODIS and VIIRS FRP values cannot be assumed to be directly equivalent.

Our project must preserve the original FRP values, understand the conditions under which they were retrieved and use scientifically supported methods for sensor-aware comparison.

FRE may be useful for future combustion-energy analysis, but its estimation requires an appropriate temporal model and should not be treated as a simple sum of sparse satellite observations.

---

## 2.8 Putting the Scientific Concepts Together

The previous sections explain the individual scientific concepts. The following example connects them.

Imagine a forest fire occurring in a selected geographical area.

1. The fire emits thermal radiation.
2. MODIS and VIIRS measure radiation in their respective spectral bands.
3. Their active-fire algorithms examine the thermal signals and the surrounding background.
4. The algorithms classify pixels and generate fire-related observations.
5. Each observation carries information such as its location, acquisition time, brightness temperature, confidence and FRP.
6. The actual ground footprint represented by a pixel depends on sensor characteristics and viewing geometry.
7. Different satellite platforms may observe the fire at different times.
8. The resulting records may contain different numbers of detections and different FRP measurements.
9. Scientific analysis must account for these differences before producing a common historical representation.

The central scientific challenge is therefore to understand the relationship between the original observations without assuming that different sensors measure exactly the same thing.

---

## 2.9 Important Scientific Misunderstandings to Avoid

| Incorrect assumption | Correct understanding |
| --- | --- |
| One hotspot means one complete fire | A hotspot is a detected satellite pixel and may contain one or more burning sources |
| A 375-m pixel always represents a perfect 375 × 375 m square | Nominal resolution does not guarantee identical ground-footprint dimensions everywhere |
| A hotspot coordinate is the exact location of the flame | It generally represents the location associated with the detected pixel |
| No hotspot means no fire | It may mean no coverage, an unusable observation or a valid non-detection |
| Brightness temperature is the actual flame temperature | It is an equivalent temperature derived from measured spectral radiance |
| FRP and FRE are the same | FRP is power; FRE is energy integrated over time |
| Higher VIIRS detection counts always mean more fire | Differences in spatial resolution, observation time and detection characteristics can change counts |
| MODIS and VIIRS FRP should simply be added | Overlapping observations may represent the same burning activity and must not be double-counted |
| Active-fire products show the full burned boundary | They identify active-fire pixels; burned-area products address the affected land surface |
| Scan and track are interchangeable | Scan is across-track; track is along-track |

---

## 2.10 Chapter Summary: What We Must Remember

By the end of this chapter, every team member should understand the following:

1. Remote sensing uses electromagnetic radiation to collect information about Earth from a distance.
2. MODIS and VIIRS are passive multispectral instruments that measure reflected and emitted radiation.
3. Active-fire products identify fire-related thermal signals at satellite observation times.
4. Burned-area products map land surfaces affected by previous burning.
5. MODIS is carried by Terra and Aqua, while VIIRS is carried by Suomi-NPP, NOAA-20 and NOAA-21.
6. The MODIS active-fire algorithm uses contextual thermal tests and additional classification checks.
7. The VIIRS 375-m active-fire algorithm builds on MODIS experience but is adapted to VIIRS's higher-resolution I-band data.
8. Pixel footprints change with viewing geometry, and scan and track describe different spatial directions.
9. Brightness Temperature, Fire Radiative Power and Fire Radiative Energy describe different quantities.
10. Differences in sensor measurements must be understood before observations can be meaningfully harmonized.

### The central scientific principle

**A satellite fire observation is a measurement made by a particular instrument, at a particular time, over a particular ground footprint and under particular observation conditions.**

Understanding all four is essential before comparing observations from different satellites.

---

## 2.11 Recommended Reading and Scientific References

The following references provide the scientific foundation for this chapter and should be retained in the project's master bibliography.

### Remote Sensing Fundamentals

1. NASA Earth Observatory. *Remote Sensing*.
    
    [https://science.nasa.gov/earth/earth-observatory/remote-sensing/](https://science.nasa.gov/earth/earth-observatory/remote-sensing/)
    
2. NOAA National Ocean Service. *What Is Remote Sensing?*
    
    [https://oceanservice.noaa.gov/facts/remotesensing.html](https://oceanservice.noaa.gov/facts/remotesensing.html)
    

### MODIS Instrument and Active-Fire Algorithm

1. NASA MODIS. *MODIS Instrument Specifications*.
    
    [https://modis.gsfc.nasa.gov/about/specifications.php](https://modis.gsfc.nasa.gov/about/specifications.php)
    
2. Giglio, L., Schroeder, W., and Justice, C. O. (2016). *The Collection 6 MODIS Active Fire Detection Algorithm and Fire Products*. Remote Sensing of Environment, 178, 31–41.
    
    DOI: [https://doi.org/10.1016/j.rse.2016.02.054](https://doi.org/10.1016/j.rse.2016.02.054)
    
3. NASA MODIS Land Team. *Thermal Anomalies/Fire Products*.
    
    [https://modis-land.gsfc.nasa.gov/fire.html](https://modis-land.gsfc.nasa.gov/fire.html)
    

### VIIRS Instrument and Active-Fire Algorithm

1. Schroeder, W., Oliva, P., Giglio, L., and Csiszar, I. A. (2014). *The New VIIRS 375 m Active Fire Detection Data Product: Algorithm Description and Initial Assessment*. Remote Sensing of Environment.
    
    [https://doi.org/10.1016/j.rse.2013.12.008](https://doi.org/10.1016/j.rse.2013.12.008)
    
2. NASA and NOAA. (2025). *Collection 2 VIIRS 375-m Active Fire Product User's Guide*, Version 1.2.
    
    [https://www.earthdata.nasa.gov/s3fs-public/2025-06/VIIRS_C2_AF-375m_User_Guide_1.2.pdf](https://www.earthdata.nasa.gov/s3fs-public/2025-06/VIIRS_C2_AF-375m_User_Guide_1.2.pdf)
    
3. NASA VIIRS Land Products. *NASA Active Fire Product*.
    
    [https://viirsland.gsfc.nasa.gov/Products/NASA/FireESDR.html](https://viirsland.gsfc.nasa.gov/Products/NASA/FireESDR.html)
    

### Satellite Platforms and Products

1. NASA. *Suomi-NPP Mission*.
    
    [https://science.nasa.gov/mission/suomi-npp/](https://science.nasa.gov/mission/suomi-npp/)
    
2. NOAA. *JPSS Overview*.
    
    [https://noaasis.noaa.gov/POLAR/JPSS/jpss.html](https://noaasis.noaa.gov/POLAR/JPSS/jpss.html)
    
3. NOAA. *NOAA-21 Is Operational*.
    
    [https://www.nesdis.noaa.gov/news/noaa-21-operational](https://www.nesdis.noaa.gov/news/noaa-21-operational)
    
4. NASA LAADS DAAC. *MCD64A1 Burned-Area Product*.
    
    [https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/MCD64A1](https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/MCD64A1)
    

### FRP, FRE and Active-Fire Science

1. Wooster, M. J., et al. (2021). *Satellite Remote Sensing of Active Fires: History and Current Status, Applications and Future Requirements*. Remote Sensing of Environment, 267, 112694.
2. Wooster, M. J., Roberts, G., Perry, G. L. W., and Kaufman, Y. J. (2005). *Retrieval of Biomass Combustion Rates and Totals from Fire Radiative Power Observations*. Journal of Geophysical Research, 110, D24311.
    
    DOI: [https://doi.org/10.1029/2005JD006318](https://doi.org/10.1029/2005JD006318)
    

# 3. DATA SOURCES AND PRODUCT SELECTION

## 3.1 Introduction

Satellite-based fire monitoring depends on the availability of reliable observations, suitable scientific products and correctly processed datasets.

MODIS and VIIRS produce several types of data products, each designed for a particular purpose. Some provide individual satellite observations, while others contain processed, gridded or summarized information.

The choice of data source and product directly affects the quality of subsequent analysis.

For example, a simple hotspot CSV file may be sufficient for displaying detected fire locations on a map. However, a more detailed scientific investigation may require complete Level-2 satellite granules containing fire masks, quality information, thermal measurements and geolocation data.

The project therefore requires a clear data-acquisition strategy that distinguishes between:

- Convenient hotspot-location data.
- Detailed science-quality satellite observations.
- Supporting geolocation and quality information.
- Historical and near-real-time products.
- Different processing collections and product versions.

This chapter introduces the major NASA data-distribution platforms and establishes the recommended data products for the research.

---

## 3.2 Understanding NASA's Earth Observation Data Infrastructure

NASA collects, processes, archives and distributes Earth-observation data through a network of systems and Distributed Active Archive Centers (DAACs).

A DAAC is a specialised data centre responsible for archiving, managing and distributing Earth-science datasets within a particular scientific discipline or mission.

Instead of providing every satellite dataset through one website, NASA distributes data through different systems according to their product type, scientific domain and processing requirements.

The following platforms are particularly relevant to this project:

| Platform | Main purpose | Relevance to our project |
| --- | --- | --- |
| NASA FIRMS | Access and visualization of active-fire locations | Quick hotspot downloads and exploration |
| LAADS DAAC | Archive and distribution of MODIS and VIIRS products | Detailed Level-2 active-fire granules |
| LP DAAC | Distribution of land-process and land-surface products | Alternative source for relevant MODIS land/fire products |
| NASA Earthdata Search | Discovery and access interface across NASA data holdings | Finding datasets, granules and product metadata |
| NASA LANCE | Near-real-time Earth-observation processing and distribution | Rapidly updated active-fire information |

These systems are complementary. They should not be treated as interchangeable data-processing platforms.

### Simplified NASA data-access structure

```
              NASA EARTH OBSERVATION
                       |
                       v
              SATELLITE INSTRUMENTS
                       |
              +--------+--------+
              |                 |
            MODIS              VIIRS
              |                 |
              +--------+--------+
                       |
                       v
               DATA PROCESSING
                       |
              +--------+--------+
              |                 |
        STANDARD PRODUCTS    NEAR REAL-TIME
              |                 |
              v                 v
          NASA DAACs         NASA LANCE
              |                 |
       +------+------+          |
       |      |      |          |
     LAADS  LP DAAC  Other     FIRMS
       |
       v
  LEVEL-2 GRANULES
       |
       v
  SCIENTIFIC PROCESSING
       |
       v
  PROJECT APPLICATION
```

The diagram shows the general distribution concept. The exact archive and availability depend on the selected product.

---

## 3.3 NASA FIRMS — Fire Information for Resource Management System

### 3.3.1 What Is NASA FIRMS?

FIRMS stands for **Fire Information for Resource Management System**.

It is a NASA platform that provides access to satellite-based active-fire and hotspot information.

FIRMS is particularly useful for users who want to identify where fires have been detected and examine their geographical distribution.

It provides active-fire information from sources including:

- MODIS on Terra.
- MODIS on Aqua.
- VIIRS on Suomi-NPP.
- VIIRS on NOAA-20.
- VIIRS on NOAA-21.
- Landsat Operational Land Imager fire and thermal-anomaly products.

The platform provides maps, downloadable files and web services for fire-related information.

### 3.3.2 What Does FIRMS Provide?

FIRMS provides several ways to access active-fire information.

| Access method | Description |
| --- | --- |
| FIRMS Fire Map | Interactive map showing detected fire locations |
| CSV download | Tabular hotspot records |
| Shapefile | Geospatial vector representation |
| KML | Geographic information for mapping applications |
| WMS | Web Map Service for displaying map layers |
| WMS-T | Web Map Service with time-dependent layers |
| Archive Download | Access to historical hotspot information |
| API | Programmatic access to supported fire information |

### 3.3.3 Understanding FIRMS Hotspot Records

A FIRMS hotspot record generally represents the centre of a pixel identified by the active-fire detection algorithm.

For example:

| Latitude | Longitude | Satellite | Acquisition time | FRP |
| --- | --- | --- | --- | --- |
| -13.0521 | -55.6243 | Terra | 14:20 UTC | 32.5 MW |
| -13.0548 | -55.6221 | Suomi-NPP | 18:45 UTC | 41.2 MW |

These values are illustrative.

A hotspot coordinate does not represent the precise location of a flame or the complete boundary of a physical fire. It identifies the location associated with the satellite pixel.

### 3.3.4 Standard FIRMS Data and Near-Real-Time FIRMS Data

FIRMS provides different processing streams.

**Near-Real-Time data**

These are rapidly generated observations intended for applications requiring recent fire information.

They are useful for:

- Quickly identifying newly detected hotspots.
- Monitoring recent fire activity.
- Developing demonstration maps.
- Testing data-ingestion workflows.

**Standard science-quality data**

These are more appropriate for consistent historical investigations and scientific comparisons.

The FIRMS Archive Download system replaces NRT observations with records extracted from standard MODIS and VIIRS active-fire products as standard data become available. NASA indicates that this replacement generally occurs after approximately two to three months and can take up to five months.

For scientific analysis, NASA advises users to use standard science-quality data rather than relying on the initial NRT record.

### 3.3.5 When Should We Use FIRMS?

FIRMS is particularly useful when we want to:

1. Quickly inspect fire locations in a selected geographical area.
2. Obtain hotspot CSV files for initial testing.
3. Compare broad MODIS and VIIRS detection distributions.
4. Check whether our own processing produces plausible detection locations.
5. Display recently detected hotspots in an interactive map.

However, FIRMS hotspot CSV files contain detected locations rather than the complete set of satellite pixels.

A point-only hotspot download does not provide all the information required to reconstruct observation coverage, identify every usable non-fire pixel or derive the complete observation-opportunity layer.

Therefore, FIRMS should support the project, but it should not be the only source used for detailed scientific processing.

Official access:

- FIRMS: [https://firms.modaps.eosdis.nasa.gov/](https://firms.modaps.eosdis.nasa.gov/)
- Active Fire Data: [https://firms.modaps.eosdis.nasa.gov/content/active_fire/](https://firms.modaps.eosdis.nasa.gov/content/active_fire/)
- Archive Download: [https://firms.modaps.eosdis.nasa.gov/download/](https://firms.modaps.eosdis.nasa.gov/download/)

---

## 3.4 LAADS DAAC — Level-1 and Atmosphere Archive & Distribution System

### 3.4.1 What Is LAADS DAAC?

LAADS DAAC is a NASA Distributed Active Archive Center responsible for archiving and distributing a range of Earth-observation products, particularly products from MODIS and VIIRS.

It provides access to satellite products, including detailed swath observations and associated scientific data layers.

LAADS is especially useful when researchers require more detailed satellite information than is available from hotspot-location CSV files.

For our project, it is the preferred primary archive for obtaining the detailed Level-2 active-fire granules required for spatial-temporal analysis.

### 3.4.2 Why Is LAADS Important?

Consider the difference between two downloads.

**Download A — Hotspot CSV**

It provides information such as:

- Fire-pixel location.
- Acquisition date and time.
- Satellite platform.
- FRP.
- Confidence or quality attributes, where available.

**Download B — Level-2 satellite granule**

It may provide:

- Complete fire-mask arrays.
- Geolocation information.
- Algorithm QA information.
- Detected fire-pixel attributes.
- Brightness-temperature information.
- FRP.
- Granule-level metadata.
- Observation geometry.

The second type is important because it provides information about the wider satellite swath, not just the pixels classified as fire detections.

### 3.4.3 Products Available Through LAADS

The major product families relevant to the project include:

| Product | Satellite | Instrument | Processing level | Nominal fire-pixel resolution |
| --- | --- | --- | --- | --- |
| MOD14 | Terra | MODIS | Level-2 | 1 km |
| MYD14 | Aqua | MODIS | Level-2 | 1 km |
| VNP14IMG | Suomi-NPP | VIIRS | Level-2 | 375 m |
| VJ114IMG | NOAA-20 | VIIRS | Level-2 | 375 m |
| VJ214IMG | NOAA-21 | VIIRS | Level-2 | 375 m |

### 3.4.4 What Is a Granule?

A granule is an individual unit of satellite data corresponding to a specific observation segment.

For a swath-based product, a granule represents a portion of the satellite's orbital observations.

For example, the VIIRS 375-m active-fire Level-2 product is distributed as short swath segments, with each granule covering approximately six minutes of satellite observations.

A single granule may contain thousands of pixels, including fire, land, water, cloud and other classifications.

A granule is not necessarily limited to one fire or one geographical study area.

### 3.4.5 How Is LAADS Data Organised?

The LAADS archive uses a directory structure that identifies the collection, product, year, day of year and file name.

A simplified example is:

```
archive/
    allData/
        5200/
            VNP14IMG/
                2025/
                    222/
                        VNP14IMG.A2025222....
                        VNP14IMG.A2025222....
```

The directory structure follows:

```
allData/
    <collection_number>/
        <product_name>/
            <year>/
                <day_of_year>/
                    <granule_file>
```

The day-of-year directory uses a numerical date representation rather than a month/day folder.

### 3.4.6 How to Search and Download from LAADS

The recommended workflow is:

**Step 1 — Create an Earthdata Login**

Visit:

[https://urs.earthdata.nasa.gov/](https://urs.earthdata.nasa.gov/)

Create an account and verify it.

**Step 2 — Open LAADS**

Visit:

[https://ladsweb.modaps.eosdis.nasa.gov/](https://ladsweb.modaps.eosdis.nasa.gov/)

Open the Find Data interface.

**Step 3 — Search for a product**

Enter the exact product identifier, such as:

- MOD14
- MYD14
- VNP14IMG
- VJ114IMG
- VJ214IMG

**Step 4 — Select the collection**

Choose the correct processing collection.

Examples:

- MODIS Collection 6.1.
- VIIRS Collection 2.

Do not select products based on the satellite name alone.

**Step 5 — Select the date range**

Specify the study period.

For initial experimentation, use a short period of a few days rather than downloading years of data.

**Step 6 — Select the geographical area**

Use a bounding box or geographical area of interest.

For example, an area can be selected using:

- Northern and southern latitude limits.
- Eastern and western longitude limits.

**Step 7 — Review the available granules**

Inspect:

- Product identifier.
- Collection.
- Acquisition time.
- Granule beginning and ending time.
- Geographic coverage.
- File size.
- Product availability.

**Step 8 — Download the selected files**

Download the relevant granules.

Use an Earthdata download token for automated downloads where required.

**Step 9 — Preserve the source files**

Store the downloaded files without changing their original content.

Record their names, source, collection and retrieval date.

### 3.4.7 Understanding the Download Formats

The selected MODIS and VIIRS products may be provided in scientific file formats such as:

| Format | Common use |
| --- | --- |
| HDF4 | MODIS Level-2 product data |
| NetCDF4/HDF5 | VIIRS Level-2 product data |
| CSV | Tabular detection records |
| Shapefile | Geospatial vector information |
| GeoJSON | Geospatial vector information |

HDF and NetCDF files can contain multiple scientific data layers, arrays and metadata.

They should not be treated like ordinary text files.

For Python processing:

- `pyhdf` or another compatible HDF4 library can be used for MODIS HDF4 files.
- `h5py` and `netCDF4` can be used for relevant HDF5/NetCDF files.
- `xarray` can help work with compatible labelled multidimensional datasets.

The exact reading library depends on the file format and internal structure of the product.

### Why LAADS Is Important for Our Project

LAADS gives us access to detailed satellite observations required for:

- Product-specific quality-control decoding.
- Observation-opportunity assessment.
- Pixel-level geometry analysis.
- Footprint construction.
- Spatial-temporal candidate matching.
- FRP comparison.
- Reproducible scientific experiments.

Official access:

[https://ladsweb.modaps.eosdis.nasa.gov/](https://ladsweb.modaps.eosdis.nasa.gov/)

---

## 3.5 LP DAAC — Land Processes Distributed Active Archive Center

### 3.5.1 What Is LP DAAC?

LP DAAC stands for **Land Processes Distributed Active Archive Center**.

It is a NASA data archive centre focused on land-surface and land-process observations.

Its datasets support research involving:

- Land cover.
- Vegetation.
- Surface reflectance.
- Land-surface temperature.
- Evapotranspiration.
- Burned areas.
- Other terrestrial environmental variables.

LP DAAC distributes many MODIS and other land-related products.

### 3.5.2 How Is LP DAAC Relevant to Fire Monitoring?

The MODIS Active Fire Product User Guide identifies both LAADS and LP DAAC as access sources for MODIS Level-2 and Level-3 fire products, including MOD14 and MYD14.

This makes LP DAAC an additional access route for relevant MODIS products.

However, not every product is necessarily available through every DAAC, and the exact product collection and version should always be checked.

### 3.5.3 What Can We Obtain from LP DAAC?

For the project, LP DAAC may be useful for accessing:

- MODIS active-fire products.
- Relevant land-surface and vegetation datasets.
- Supporting land-cover information.
- Other environmental datasets useful for contextual analysis.

### 3.5.4 LP DAAC Versus LAADS

| Characteristic | LAADS DAAC | LP DAAC |
| --- | --- | --- |
| Main focus | MODIS, VIIRS and atmospheric/related products | Land-process and land-surface products |
| MODIS active-fire availability | Yes | Yes, as documented in the MODIS fire guide |
| VIIRS active-fire granules | Main archive route used in our selection | Verify product availability individually |
| Main project use | Primary detailed active-fire data access | Alternative MODIS access and supporting land data |

### 3.5.5 When Should We Use LP DAAC?

Use LP DAAC when:

- A relevant MODIS product is available there.
- A land-related supporting dataset is required.
- The product has a useful DOI and metadata record.
- An alternative access route is needed.

For detailed MODIS–VIIRS active-fire swath analysis, our primary download workflow should remain centred on LAADS.

Official access:

[https://lpdaac.usgs.gov/](https://lpdaac.usgs.gov/)

---

## 3.6 NASA Earthdata Search

### 3.6.1 What Is Earthdata Search?

NASA Earthdata Search is a discovery and access interface for NASA Earth-observation datasets.

It allows users to search for data across multiple NASA missions and DAACs.

Users can search according to:

- Product name.
- Scientific keywords.
- Satellite platform.
- Instrument.
- Date range.
- Geographic area.
- Available data collections.

Earthdata Search helps users discover which datasets exist and where they are distributed.

It should be understood as a data-discovery and access interface, not as a separate satellite instrument or fire-processing algorithm.

### 3.6.2 Why Is It Useful?

Suppose a researcher wants MODIS active-fire observations for a particular period.

Instead of manually visiting different data-centre websites, the researcher can search Earthdata Search for the desired product and inspect the available dataset records.

The dataset record can provide information such as:

- Product description.
- Platform and instrument.
- Processing collection.
- Spatial and temporal coverage.
- Data provider.
- Access links.
- Dataset documentation.

### 3.6.3 How to Use Earthdata Search

1. Open [https://search.earthdata.nasa.gov/](https://search.earthdata.nasa.gov/)
2. Sign in using Earthdata Login when required.
3. Search for the product identifier, such as `MOD14` or `VNP14IMG`.
4. Apply temporal filters.
5. Select the geographical area.
6. Open the dataset record.
7. Check the product description, collection and provider.
8. Follow the available data-access links.

### 3.6.4 Earthdata Search Versus LAADS

| Earthdata Search | LAADS DAAC |
| --- | --- |
| Helps discover NASA datasets across archives | Provides access to products held in the LAADS archive |
| Searches across different missions and DAACs | Specialised access to LAADS products |
| Useful for understanding dataset availability | Useful for selecting and downloading detailed granules |
| Provides dataset-level metadata and access routes | Provides product-specific archive and download tools |

### Why this matters for our project

Earthdata Search is useful when investigating new datasets, verifying product availability and discovering supporting data.

LAADS remains the preferred archive for the selected MODIS and VIIRS active-fire Level-2 granules.

Official access:

[https://search.earthdata.nasa.gov/](https://search.earthdata.nasa.gov/)

---

## 3.7 Understanding Product Identifiers

A product identifier is a short name used to identify a specific satellite data product.

The name usually provides information about the instrument, platform or scientific measurement.

For example:

| Product identifier | Meaning |
| --- | --- |
| MOD14 | Terra MODIS Level-2 active-fire product |
| MYD14 | Aqua MODIS Level-2 active-fire product |
| VNP14IMG | Suomi-NPP VIIRS 375-m Level-2 active-fire product |
| VJ114IMG | NOAA-20 VIIRS 375-m Level-2 active-fire product |
| VJ214IMG | NOAA-21 VIIRS 375-m Level-2 active-fire product |

Understanding these identifiers helps prevent downloading the wrong dataset.

### 3.7.1 Important Product Families

Our initial dataset selection will focus on the following families.

**MODIS Level-2 products**

- MOD14 — Terra active-fire observations.
- MYD14 — Aqua active-fire observations.

These products preserve individual swath observations and are suitable for detailed fire-pixel analysis.

**VIIRS 375-m Level-2 products**

- VNP14IMG — Suomi-NPP.
- VJ114IMG — NOAA-20.
- VJ214IMG — NOAA-21.

These products provide detailed VIIRS active-fire observations.

**Complementary VIIRS 750-m products**

A separate 750-m VIIRS active-fire product family is also available.

It can be useful for certain continuity comparisons because its nominal spatial resolution is closer to the 1-km MODIS active-fire product.

However, the initial project should prioritise the 375-m VIIRS products because they provide the detailed observations required for the proposed footprint-aware approach.

The 750-m products can be considered as an additional comparison dataset rather than mixed into the primary 375-m record.

---

## 3.8 Product and Collection Versions

### 3.8.1 What Is a Product Collection?

A collection is a versioned release of a satellite data product.

NASA may reprocess satellite data when improvements are made to:

- Calibration.
- Geolocation.
- Processing algorithms.
- Quality-control procedures.
- Data formats.
- Retrieval methods.

A new collection can therefore produce observations that differ from earlier releases.

This is important because data from different collections should not automatically be treated as identical.

### 3.8.2 MODIS Collection 6.1

The MODIS active-fire products used in our project are based on Collection 6.1.

| Satellite | Product | Collection |
| --- | --- | --- |
| Terra | MOD14 | Collection 6.1 |
| Aqua | MYD14 | Collection 6.1 |

The LAADS product catalogue identifies the MOD14 and MYD14 Level-2 products under ArchiveSet 61, corresponding to MODIS Collection 6.1.

Collection 6.1 includes refinements to the Collection 6 active-fire processing.

For project documentation and reproducibility, the full collection and processing version should be retained rather than recording only the word MODIS.

### 3.8.3 VIIRS Collection 2

The selected VIIRS 375-m active-fire products are documented under Collection 2.

| Satellite | Product | Selected active-fire collection |
| --- | --- | --- |
| Suomi-NPP | VNP14IMG | Collection 2 |
| NOAA-20 | VJ114IMG | Collection 2 |
| NOAA-21 | VJ214IMG | Verify the granule metadata and archive collection |

The Collection 2 VIIRS 375-m Active Fire Product User Guide describes the Collection 2 improvements.

Important improvements include:

- Better Level-1B radiance and geolocation inputs.
- Improved handling of abnormal radiometric conditions.
- Use of new quality flags.
- Reduction of spurious detections associated with earlier processing.
- More efficient NetCDF compression.

The product guide is version 1.2, dated June 2025. This is the version of the documentation, not a change from Collection 2 to Collection 2.1.

### 3.8.4 Collection 2 Versus Collection 2.1: An Important Distinction

The expression Collection 2.1 does not automatically apply to every VIIRS product.

Some VIIRS Level-1 radiance and geolocation products have their own 2.1 releases, including certain NOAA-platform products.

However, the 375-m active-fire product must be identified according to its own product collection, archive record and file metadata.

For the active-fire products selected here, use the Collection 2 documentation and verify the specific granule's version before processing.

Do not identify an active-fire product as Collection 2.1 merely because a related Level-1 input product has a 2.1 release.

### 3.8.5 Understanding a File Name

Satellite data file names often contain useful information about the product, acquisition date, time, collection and processing version.

Consider an illustrative VIIRS filename:

`VJ114IMG.A2026071.0000.002.2026071204729.nc`

Its components can be interpreted as follows:

| Component | Meaning |
| --- | --- |
| VJ114IMG | Product and platform |
| A2026071 | Acquisition year 2026, day 071 |
| 0000 | Granule start time in the product's time convention |
| 002 | Collection identifier |
| 2026071204729 | Processing timestamp |
| .nc | NetCDF file extension |

Similarly, a MODIS filename may look like:

`MOD14.A2002003.0030.061.2020066185424.hdf`

| Component | Meaning |
| --- | --- |
| MOD14 | Terra MODIS active-fire product |
| A2002003 | Acquisition year 2002, day 003 |
| 0030 | Acquisition time |
| 061 | Collection 6.1 |
| 2020066185424 | Processing timestamp |
| .hdf | HDF file extension |

The exact interpretation of file-name fields must be verified against the relevant product guide.

### 3.8.6 Why Must We Record the Collection?

Imagine we compare:

- MODIS Collection 6.
- MODIS Collection 6.1.
- VIIRS Collection 1.
- VIIRS Collection 2.

If their processing differences are ignored, we may attribute differences caused by reprocessing to actual differences in burning activity.

To prevent this, every record and derived dataset must retain the correct product and collection information.

**Project rule:** Never combine different collection versions silently. If different versions must be compared, treat that as a separate, documented experiment.

---

## 3.9 Standard Processing Versus Near-Real-Time Processing

Satellite observations can be distributed through different processing streams.

Two important categories are standard science-quality processing and near-real-time processing.

### 3.9.1 Standard Processing

Standard processing is designed to produce a consistent scientific data record.

It is generally more suitable for:

- Historical research.
- Long-term time-series analysis.
- Sensor comparisons.
- Scientific publications.
- Reproducible experiments.

Standard products can incorporate the relevant processing, calibration, ancillary information and geolocation refinements that may not be available immediately after observation.

### 3.9.2 Near-Real-Time Processing

Near-Real-Time (NRT) processing is designed to provide information rapidly after satellite observations become available.

It is particularly useful for:

- Recent fire monitoring.
- Operational situational awareness.
- Rapidly updated maps.
- Early fire-management information.

NRT data are made available more quickly, but may subsequently be replaced or reprocessed as standard products become available.

For example, FIRMS states that NRT active-fire data are replaced by standard science-quality observations as they become available, usually after two to three months and potentially up to five months.

### 3.9.3 Comparison

| Characteristic | Standard processing | Near-real-time processing |
| --- | --- | --- |
| Primary purpose | Scientific consistency | Timely availability |
| Processing speed | Slower | Faster |
| Historical analysis | Preferred | Generally not preferred as the final record |
| Long-term comparison | More suitable | Requires caution |
| Reprocessing | Standard product versioning | May be replaced or updated |
| Operational monitoring | Less immediate | More suitable |

### 3.9.4 Does NRT Always Mean a Different Fire-Detection Algorithm?

Not necessarily.

The details depend on the product family and production stream.

For the VIIRS 375-m NRT vector products, NASA notes that NRT locations may be subject to geolocation errors or reprocessing. Some Level-2 fire-detection routines are the same as standard processing routines, but geolocation and upstream processing differences can still affect comparisons.

Therefore, we should not assume that every NRT product is scientifically unusable. Instead, we should select the processing stream according to the intended purpose and product-specific documentation.

### 3.9.5 Which Should Our Project Use?

Our primary scientific experiments should use standard science-quality products.

NRT data may be used for:

- A live or recent hotspot demonstration.
- Testing a rapid ingestion interface.
- Showing how the application could display recent fire observations.

However, standard and NRT observations should not be mixed into the same scientific dataset without clearly recording their processing type and handling their differences.

**Project rule: Use standard science-quality data for historical analysis and sensor harmonization. Use NRT data only for clearly identified near-real-time demonstrations or dedicated experiments.**

---

## 3.10 Recommended Data Selection for the Project

Based on the research objective, data requirements and available product documentation, the following selection is recommended.

### 3.10.1 Primary Data Products

| Sensor platform | Product | Collection | Resolution | Role |
| --- | --- | --- | --- | --- |
| Terra MODIS | MOD14 | 6.1 | 1 km | Primary MODIS observations |
| Aqua MODIS | MYD14 | 6.1 | 1 km | Primary MODIS observations |
| Suomi-NPP VIIRS | VNP14IMG | 2 | 375 m | Primary VIIRS observations |
| NOAA-20 VIIRS | VJ114IMG | 2 | 375 m | Primary VIIRS observations |
| NOAA-21 VIIRS | VJ214IMG | Verify product metadata | 375 m | Primary VIIRS observations |

The exact collection and availability of each selected granule must be checked before inclusion.

### 3.10.2 Why Choose Level-2 Data?

Level-2 products contain individual geolocated swath observations or retrievals.

They are particularly useful for:

- Pixel-level analysis.
- Fire-mask interpretation.
- Quality assessment.
- Acquisition-time comparisons.
- Footprint construction.
- Cross-sensor candidate matching.

Level-3 products are spatially or temporally aggregated.

They can be valuable for broad historical statistics but may hide individual detections and the original relationship between observations.

Therefore, Level-2 products should be the primary input for detailed observation matching.

Level-3 products can be used as supplementary datasets when appropriate.

### 3.10.3 Supporting Data

In addition to the primary active-fire products, the following information may be required:

| Supporting information | Why it is needed |
| --- | --- |
| Geolocation data | To locate the ground area associated with each pixel |
| Fire masks | To identify fire, non-fire and other pixel classes |
| Algorithm QA | To assess observation quality and processing conditions |
| Time metadata | To establish actual acquisition times |
| Land-cover information | To support regional and surface-type analysis |
| Cloud information | To interpret observation limitations |
| Independent imagery | To support selected validation cases |

Some of these layers are contained within the primary Level-2 granules, while others may require separate datasets.

### 3.10.4 Initial Download Strategy

The project should begin with a small, controlled dataset.

A recommended first experiment is:

1. Select one geographical study area.
2. Select a short period with overlapping MODIS and VIIRS observations.
3. Download Terra and Aqua MODIS Level-2 fire granules.
4. Download relevant VIIRS 375-m Level-2 fire granules.
5. Inspect their data layers and metadata.
6. Confirm that the corresponding geolocation and quality information is available.
7. Process a small number of granules successfully.
8. Expand the study period and geographical coverage only after the initial workflow is verified.

This reduces unnecessary downloads and helps identify product-format and processing issues early.

---

## 3.11 Data-Access and Authentication Requirements

### 3.11.1 NASA Earthdata Login

Several NASA data-access services require users to authenticate through Earthdata Login.

An account may be needed for:

- Downloading selected granules.
- Using authenticated archive links.
- Accessing automated download services.
- Generating download tokens.

Create an account at:

[https://urs.earthdata.nasa.gov/](https://urs.earthdata.nasa.gov/)

### 3.11.2 Earthdata Download Token

For automated data acquisition, NASA provides download-token mechanisms.

A token can be used by supported command-line tools and scripts to authenticate downloads.

LAADS also provides a dedicated download-token mechanism for its archive. An Earthdata Download token can be used across Earthdata sites, although LAADS notes that its dedicated token may offer better download performance when available.

### 3.11.3 Secure Credential Handling

The project must not expose access tokens or credentials.

Follow these rules:

- Store tokens in environment variables.
- Do not commit tokens to GitHub.
- Do not hardcode credentials in Python scripts.
- Do not include access tokens in public logs.
- Use a local `.env` file where required.
- Keep `.env` files excluded through `.gitignore`.

For example:

```
.env
EARTHDATA_TOKEN=your_private_token
```

The token must remain private and should never be included in the public repository.

---

## 3.12 Data Licensing, Reuse and Citation Requirements

### 3.12.1 Are NASA Earth-Observation Data Free to Use?

NASA provides broad and open access to Earth-science data.

LAADS specifically states that its distributed data products are supplied without monetary charge and have no restrictions on subsequent use or redistribution.

Its data-use guidance also states that these data products are not copyrighted, while requesting that users acknowledge and cite the data and their producers.

However, users should still inspect the individual product's metadata and any restrictions associated with external or third-party material.

### 3.12.2 Does Free Access Mean We Do Not Need to Give Credit?

No.

Even when scientific data are freely reusable, proper attribution is important.

Citations acknowledge:

- Principal investigators.
- Algorithm developers.
- Data producers.
- Data-processing teams.
- Data archives and distributors.

Data citations also help researchers identify the exact products and versions used in a study.

### 3.12.3 What Should Be Included in a Data Citation?

A useful dataset citation should include:

1. Author or responsible project.
2. Publication or release year.
3. Full product name.
4. Collection or version.
5. Data provider or DAAC.
6. Digital Object Identifier (DOI), when available.
7. Date of access, where appropriate.

An example structure is:

Author(s). (Year). Product title, collection/version. Data provider or DAAC. DOI.

The exact citation should be taken from the product's official landing page or recommended citation information.

### 3.12.4 Images and Third-Party Materials

Scientific satellite data and photographs should not automatically be treated as having identical reuse conditions.

For images, photographs and external map layers:

- Check their individual credit information.
- Follow the associated image-use instructions.
- Cite the source organisation.
- Check the licence of any external basemap or third-party imagery.

A map application may use NASA observations alongside other services. Each external data source and software service may have separate terms.

### 3.12.5 Recommended Attribution Practice

All datasets used in the research should be listed in a data-source register.

The repository and final research documentation should clearly identify:

- The product and platform.
- The collection.
- The data provider.
- The acquisition period.
- The access date.
- The product DOI or citation.
- Any modifications or transformations performed.

---

## 3.13 Data Provenance and Dataset Management

Obtaining the correct dataset is only the first step.

We must also maintain a record of where every file came from and how it was processed.

This is called data provenance.

For each downloaded file, preserve the following information:

| Field | Purpose |
| --- | --- |
| dataset_id | Unique dataset identifier |
| product_name | MOD14, MYD14 or VIIRS product |
| platform | Terra, Aqua, Suomi-NPP, NOAA-20 or NOAA-21 |
| instrument | MODIS or VIIRS |
| collection | Processing collection |
| product_version | Product software or release version, where available |
| processing_type | Standard, NRT or another production stream |
| acquisition_start | Beginning of observation period |
| acquisition_end | End of observation period |
| granule_id | Original granule identifier |
| source_archive | FIRMS, LAADS, LP DAAC or another provider |
| original_filename | Original downloaded filename |
| downloaded_at_utc | Time when the file was downloaded |
| file_size | Size of the source file |
| checksum | File-integrity value, preferably SHA-256 |
| doi | Dataset DOI, when available |

### Recommended Directory Structure

The original data should be stored separately from processed outputs.

```
project/
│
├── data/
│   │
│   ├── raw/
│   │   ├── modis/
│   │   │   ├── terra/
│   │   │   └── aqua/
│   │   │
│   │   └── viirs/
│   │       ├── snpp/
│   │       ├── noaa20/
│   │       └── noaa21/
│   │
│   ├── metadata/
│   │   ├── dataset_manifest.csv
│   │   ├── granule_inventory.csv
│   │   └── source_references.md
│   │
│   ├── processed/
│   │   ├── observations/
│   │   ├── quality_control/
│   │   ├── opportunity/
│   │   ├── footprints/
│   │   └── matching/
│   │
│   └── exports/
│       ├── csv/
│       ├── geojson/
│       └── reports/
│
└── documentation/
    ├── data_sources.md
    ├── product_selection.md
    └── processing_history.md
```

Original source files must remain unchanged.

If a file needs to be reprocessed, the result should be written to a separate output location.

### Why Is This Important?

Suppose two team members produce different matching results.

Without knowing the exact source files, collections, filters and processing parameters, it may be difficult to understand the difference.

A data manifest and provenance record help reproduce the experiment and identify the source of inconsistencies.

---

## 3.14 Final Data-Source Strategy

The different NASA platforms serve different roles in the research workflow.

| Requirement | Recommended source |
| --- | --- |
| Quick hotspot exploration | NASA FIRMS |
| Quick CSV hotspot downloads | FIRMS Archive Download |
| Detailed MODIS Level-2 observations | LAADS DAAC or the documented LP DAAC route |
| Detailed VIIRS 375-m Level-2 observations | LAADS DAAC |
| Discover NASA products across multiple archives | Earthdata Search |
| Rapidly updated hotspot information | NASA LANCE/FIRMS NRT |
| Historical science-quality comparison | Standard processing products |

### Final Project Decision

The primary scientific dataset will consist of standard-quality Level-2 MODIS and VIIRS active-fire observations.

MODIS Collection 6.1 and VIIRS Collection 2 will be used according to the product-specific official documentation and the metadata of the actual downloaded granules.

FIRMS will be used as a convenient source for initial hotspot exploration and supporting verification. LAADS will be the preferred source for detailed swath granules, including the data layers required for quality control and observation-opportunity analysis.

LP DAAC and Earthdata Search will provide alternative access and dataset-discovery capabilities where appropriate.

The project will maintain complete product-version information and data provenance so that every scientific result can be traced back to its original satellite observations.

---

## 3.15 Chapter Summary

The most important points to remember are:

1. NASA provides different platforms for discovering, downloading and distributing Earth-observation data.
2. FIRMS is convenient for viewing and downloading detected hotspot locations.
3. LAADS is the preferred source for detailed MODIS and VIIRS Level-2 granules.
4. LP DAAC provides access to relevant MODIS land/fire products and supporting land datasets.
5. Earthdata Search helps discover NASA datasets across different archives.
6. MODIS Collection 6.1 and VIIRS Collection 2 are the recommended starting versions for the selected active-fire products.
7. Standard science-quality processing is preferred for the project's historical scientific comparisons.
8. NRT data are useful for rapid monitoring but must be clearly distinguished from standard data.
9. Product identifiers, collection versions, original filenames and source information must be preserved.
10. Data should be properly cited and managed with reproducible provenance.

### Central Data-Management Principle

**The quality of a scientific result depends not only on the algorithm used, but also on selecting the correct source dataset, product version, processing stream and observation information.**

The next stage is to ensure that the downloaded satellite records are correctly understood, validated and converted into a consistent data structure.

# 4. LITERATURE REVIEW

## 4.1 Introduction

Satellite-based active-fire monitoring has been widely studied because of its importance in understanding wildfires, agricultural burning, biomass combustion and their environmental impacts.

Over the past two decades, MODIS and VIIRS have become two important sources of global active-fire observations. Their products provide information about the geographical location of detected fire pixels, observation time, thermal characteristics, confidence and Fire Radiative Power (FRP).

However, the availability of observations from multiple satellite instruments creates a scientific challenge. Different instruments observe the Earth's surface using different spatial resolutions, spectral characteristics, observation geometries and detection algorithms.

Consequently, the same burning activity may generate different satellite observations. These differences can affect hotspot counts, FRP estimates, spatial patterns and long-term fire statistics.

Previous research has investigated these issues from several perspectives, including:

1. Development and validation of MODIS active-fire detection algorithms.
2. Development of the VIIRS 375-m active-fire product.
3. Comparison of MODIS and VIIRS observations.
4. Differences in FRP retrievals and sensor sensitivity.
5. Detection limitations caused by pixel size, viewing geometry and clouds.
6. Methods for accounting for sensor-specific observation characteristics.
7. Tools and systems for processing, analysing and visualising satellite fire observations.

This chapter reviews the most relevant research and existing tools to establish the scientific foundation for the proposed processing framework.

### 4.1.1 Purpose of the Literature Review

The literature review has five main purposes:

- Understand how MODIS and VIIRS active-fire products are generated.
- Identify the scientific reasons behind differences in their observations.
- Examine existing methods for improving cross-sensor comparability.
- Understand detection limitations and uncertainty.
- Identify research and implementation opportunities for the project.

The review focuses primarily on peer-reviewed scientific studies, official product documentation and existing software implementations.

---

## 4.2 MODIS Active-Fire Research

### 4.2.1 Development of MODIS Active-Fire Detection

MODIS has provided global active-fire observations through the Terra and Aqua satellites since 2000 and 2002, respectively.

Its active-fire detection algorithm identifies pixels with thermal characteristics consistent with active burning.

An important feature of MODIS fire detection is its contextual approach.

Instead of identifying a fire using only a fixed temperature threshold, the algorithm evaluates the thermal signal of a suspected fire pixel in relation to its surrounding background.

The algorithm also considers observation conditions and possible sources of false detections.

MODIS active-fire research has therefore focused on:

- Improving fire-detection algorithms.
- Reducing false detections.
- Improving the detection of relatively small fires.
- Evaluating detection confidence.
- Understanding the effects of observation conditions.
- Producing more reliable FRP estimates.

### 4.2.2 Key Research Paper 1

**The Collection 6 MODIS Active Fire Detection Algorithm and Fire Products**

Authors: Louis Giglio, Wilfrid Schroeder and Christopher O. Justice.

Publication: 2016.

Journal: Remote Sensing of Environment, Volume 178, Pages 31–41.

DOI: [https://doi.org/10.1016/j.rse.2016.02.054](https://doi.org/10.1016/j.rse.2016.02.054)

#### Research Objective

The paper describes the Collection 6 MODIS active-fire detection algorithm and evaluates the performance of the associated fire products.

The researchers investigated improvements in the detection algorithm and compared product performance against earlier Collection 5 processing.

#### Major Contributions

The study describes improvements involving:

1. Fire-detection algorithm performance.
2. Detection confidence and classification.
3. False-alarm reduction.
4. Identification of fires in different geographical environments.
5. Improvements in the retrieval and interpretation of fire-related information.

The study reported an overall improvement in Collection 6 product performance, including reductions in false alarms in certain regions and improvements in detection probability in boreal regions.

#### Scientific Importance

The paper demonstrates that a satellite fire product is strongly influenced by the algorithm and processing collection used to generate it.

Two records from the same instrument family should therefore not automatically be treated as equivalent when they come from different processing versions.

It also provides an important foundation for understanding contextual fire detection, confidence information and the limitations of MODIS observations.

#### Relevance to Our Project

This research is important for understanding the MODIS side of the cross-sensor comparison.

It helps establish why our processing must preserve:

- Original MODIS confidence information.
- Product and collection versions.
- Available quality fields.
- Thermal information.
- Original FRP measurements.

Our selected historical MODIS active-fire products use Collection 6.1. The Collection 6 paper is an important algorithm foundation, but it should not be described as a direct evaluation of every Collection 6.1 product release.

### 4.2.3 Key Research Paper 2

**Validation of GOES and MODIS Active Fire Detection Products Using ASTER and ETM+ Data**

Authors: Wilfrid Schroeder, Elaine Prins, Louis Giglio, Ivan Csiszar, Christopher Schmidt, Jeffrey Morisette and Douglas Morton.

Publication: 2008.

Journal: Remote Sensing of Environment, Volume 112, Issue 5, Pages 2711–2726.

DOI: [https://doi.org/10.1016/j.rse.2008.01.005](https://doi.org/10.1016/j.rse.2008.01.005)

#### Research Objective

The researchers investigated the performance of MODIS and GOES active-fire detection products using higher-spatial-resolution imagery.

ASTER and Landsat 7 ETM+ observations, with approximately 30-m spatial resolution, were used as reference information for evaluating active-fire detections.

The study focused on Brazilian Amazonia.

#### Major Contributions

The paper investigated two important error types:

**A. Omission error**

An omission error occurs when a fire exists but the satellite product fails to report it.

Possible causes include:

- Small fire size.
- Insufficient thermal contrast.
- Cloud obstruction.
- Background surface conditions.
- Satellite observation timing.

**B. Commission error**

A commission error occurs when the product reports a fire detection that is not supported by the reference evidence.

Possible causes include:

- Non-fire thermal anomalies.
- Reflective surfaces.
- Industrial heat sources.
- Other environmental conditions.

The research demonstrated that active-fire products can miss substantial numbers of fires and that their detection and false-alarm performance depends on environmental conditions.

#### Scientific Importance

A satellite detection dataset should not be treated as a complete record of all physical fires.

The absence of a reported hotspot does not necessarily mean that no fire existed.

This research also demonstrates the importance of using independent reference observations instead of assuming that one satellite product is the perfect reference for another.

#### Relevance to Our Project

This study provides a foundation for developing an independent validation strategy.

For our matching experiments, it is important to distinguish:

- A correctly identified candidate relationship.
- An incorrectly identified candidate relationship.
- A possible relationship that the algorithm failed to identify.
- An observation that cannot be evaluated because the available reference evidence is insufficient.

The study also supports the need to communicate omission and commission limitations in the final application.

---

## 4.3 VIIRS Active-Fire Research

### 4.3.1 Development of the VIIRS Active-Fire Product

VIIRS was developed to provide broad Earth observation capabilities while extending and complementing the historical MODIS record.

The VIIRS 375-m active-fire product uses higher-spatial-resolution I-band observations for detailed fire detection.

Its algorithm builds upon the contextual fire-detection approach used by MODIS but is adapted to the characteristics of VIIRS.

These include:

- Different spectral response characteristics.
- Higher spatial resolution.
- Different pixel geometry.
- Pixel saturation behaviour.
- Instrument-specific quality information.
- Differences in fire-detection sensitivity.

The 375-m product is especially useful for identifying relatively small fire signals and representing the spatial structure of larger burning areas.

### 4.3.2 Key Research Paper 3

**The New VIIRS 375 m Active Fire Detection Data Product: Algorithm Description and Initial Assessment**

Authors: Wilfrid Schroeder, Patricia Oliva, Louis Giglio and Ivan A. Csiszar.

Publication: 2014.

Journal: Remote Sensing of Environment, Volume 143, Pages 85–96.

DOI: [https://doi.org/10.1016/j.rse.2013.12.008](https://doi.org/10.1016/j.rse.2013.12.008)

#### Research Objective

The study introduces the VIIRS 375-m active-fire detection algorithm and evaluates its initial performance.

The researchers developed an algorithm that uses primarily the 375-m middle-infrared and thermal-infrared imagery.

The algorithm was designed to identify daytime and nighttime active fires and other thermal anomalies.

#### Major Contributions

The paper provides:

1. The design and implementation of the VIIRS 375-m active-fire algorithm.
2. An explanation of the input spectral measurements.
3. A contextual approach to fire detection.
4. Analysis of pixel saturation and other instrumental effects.
5. Initial assessment of commission errors.
6. Comparison with the VIIRS 750-m product.

The research reported improved fire-mapping capability compared with the 750-m baseline product and more coherent fire-perimeter delineation compared with the nominal 1-km MODIS active-fire product.

The study reported variable but relatively small commission errors for nominal-confidence fire pixels in its initial global assessment.

#### Scientific Importance

The paper establishes that higher spatial resolution can improve the representation of smaller and spatially distributed fires.

However, a greater number of detected pixels does not necessarily mean a greater number of physical fire events.

One physical fire may be represented by multiple VIIRS fire pixels.

#### Relevance to Our Project

This paper is fundamental to understanding the differences between the MODIS and VIIRS observation records.

It supports the need to:

- Preserve individual VIIRS fire-pixel records.
- Use the available pixel-position information.
- Consider actual footprint geometry.
- Understand the VIIRS fire mask and quality fields.
- Avoid interpreting the raw VIIRS detection count as a physical fire count.

### 4.3.3 Important VIIRS Detection Considerations

The VIIRS 375-m product has several characteristics relevant to scientific comparisons.

**Pixel saturation**

Very strong thermal signals can exceed the useful measurement range of a spectral channel.

This can affect the interpretation and retrieval of fire-related measurements.

**Pixel aggregation**

The effective footprint of the VIIRS observation changes with scan position.

The instrument applies different sampling and aggregation configurations across the scan.

**Bow-tie deletion**

Some overlapping observations are removed during product processing to reduce redundant sampling.

This means that not every possible ground location in the swath is represented by an ordinary transmitted pixel observation.

**FRP retrieval**

The band used for fire detection is not necessarily identical to the measurement used for retrieving FRP.

The VIIRS 375-m product uses additional thermal information for FRP retrieval because the I4 signal can experience saturation or folding effects.

#### Relevance to Our Project

These properties are important when creating a spatial footprint and interpreting observation coverage.

A nominal 375-m resolution must not be interpreted as a guarantee that every fire pixel has the same square ground footprint.

The official VIIRS Collection 2 375-m Active Fire Product User Guide should be used when implementing product-specific quality decoding and data interpretation.

### **4.3.4 Official MODIS and VIIRS Algorithm Documentation**

Peer-reviewed research papers explain the scientific principles and evaluation of satellite fire-detection systems. However, implementing the algorithms and interpreting their data products also requires official technical documentation.

The product guides and algorithm technical documents published by NASA and NOAA provide the authoritative descriptions of product fields, processing procedures, quality classifications and retrieval information.

**A. MODIS Active-Fire Algorithm Technical Background**

Source: NASA MODIS Fire and Thermal Anomalies Documentation.

[https://modis-fire.umd.edu/](https://modis-fire.umd.edu/)

The MODIS active-fire algorithm documentation describes the contextual fire-detection procedure and the scientific measurements used to classify active-fire pixels.

Important topics include:

- Thermal-channel inputs.
- Background estimation.
- Contextual threshold tests.
- Daytime and nighttime processing.
- Cloud and other interference tests.
- Fire-mask classifications.
- Confidence information.
- FRP retrieval.
- Product limitations.

**Relevance:** This documentation is necessary for interpreting the selected MOD14 and MYD14 products and for implementing product-specific data and quality processing.

**B. MODIS Active-Fire Product User Guide**

Source: NASA Land Processes Distributed Active Archive Center.

[https://lpdaac.usgs.gov/documents/1005/MOD14_User_Guide_V61.pdf](https://lpdaac.usgs.gov/documents/1005/MOD14_User_Guide_V61.pdf)

This guide provides technical information about MODIS Collection 6.1 active-fire products.

Important topics include:

- Product descriptions and identifiers.
- File structure.
- Data layers.
- Scientific data types.
- Acquisition information.
- Quality fields.
- Product interpretation.
- Collection-specific details.

**Relevance:** It provides the technical reference for reading and validating MOD14 and MYD14 observations.

**C. VIIRS 375-m Active-Fire Algorithm and Product Documentation**

Source: NASA and NOAA VIIRS Active-Fire Product Documentation.

[https://www.earthdata.nasa.gov/s3fs-public/2025-06/VIIRS_C2_AF-375m_User_Guide_1.2.pdf](https://www.earthdata.nasa.gov/s3fs-public/2025-06/VIIRS_C2_AF-375m_User_Guide_1.2.pdf)

The VIIRS Collection 2 375-m Active Fire Product User Guide describes the data structure and processing information required to interpret VIIRS active-fire observations.

Important topics include:

- I-band and M-band information.
- Fire-mask classifications.
- Algorithm QA.
- Fire-pixel coordinates.
- Line and sample indices.
- Brightness-temperature fields.
- FRP retrieval.
- Bow-tie deletion.
- Product limitations.

**Relevance:** This is a key implementation reference for decoding VIIRS fire masks, extracting detected fire records and associating them with their corresponding swath geolocation information.

**D. MODIS and VIIRS Instrument Specifications**

Sources:

- NASA MODIS: [https://modis.gsfc.nasa.gov/about/specifications.php](https://modis.gsfc.nasa.gov/about/specifications.php)
- NOAA JPSS: [https://www.nesdis.noaa.gov/our-satellites/currently-flying/joint-polar-satellite-system](https://www.nesdis.noaa.gov/our-satellites/currently-flying/joint-polar-satellite-system)

The instrument documentation describes:

- Spectral bands and wavelength ranges.
- Spatial resolutions.
- Swath characteristics.
- Orbital and observation characteristics.
- Instrument capabilities.
- Satellite-platform information.

**Relevance:** These references provide the basis for understanding instrumental differences that influence spatial and measurement comparability.

**Importance of Official Documentation**

Official product documentation must be used whenever a scientific data field, fire-mask class, quality flag, acquisition-time field or product-version characteristic is interpreted.

Research papers provide scientific context, but they do not replace the exact product-specific documentation required for implementation.

---

## 4.4 Cross-Sensor Comparisons: MODIS and VIIRS

### 4.4.1 Why Is Cross-Sensor Comparison Necessary?

MODIS and VIIRS provide complementary active-fire observations.

MODIS provides a long historical record, while VIIRS provides more spatially detailed fire observations.

However, their observations differ because of:

- Spatial resolution.
- Pixel footprint geometry.
- Spectral characteristics.
- Viewing angle.
- Acquisition time.
- Detection sensitivity.
- Processing algorithms.
- Environmental conditions.

These differences can create discontinuities when the two records are combined.

For example, the introduction of VIIRS into an existing MODIS-based historical analysis may increase the number of reported hotspots even when the underlying physical fire activity has not changed by the same proportion.

This is known as a sensor-induced discontinuity.

### 4.4.2 Key Research Paper 4

**Comparison of Fire Radiative Power Estimates From VIIRS and MODIS Observations**

Authors: Fangjun Li, Xiaoyang Zhang, Shobha Kondragunta and Ivan Csiszar.

Publication: 2018.

Journal: Journal of Geophysical Research: Atmospheres, Volume 123, Issue 9, Pages 4545–4563.

DOI: [https://doi.org/10.1029/2017JD027823](https://doi.org/10.1029/2017JD027823)

#### Research Objective

The study investigated the relationship between MODIS and VIIRS fire characterization and FRP measurements.

It examined sensor performance across different viewing angles and spatial scales, ranging from individual fire clusters to continental and global grids.

#### Major Findings

The research found that:

1. VIIRS fire characterization capability was comparatively consistent across the satellite swath.
2. MODIS fire characterization was more strongly influenced by viewing zenith angle.
3. MODIS and VIIRS FRP relationships depended on the spatial scale of analysis.
4. Their FRP estimates were generally comparable at some fire-cluster scales, although differences remained for particular fire types.
5. Continental and global FRP comparisons showed different relationships and seasonal variations.

The study found that the VIIRS and MODIS relationship changes when the analysis moves from individual fire clusters to larger geographical aggregates.

#### Scientific Importance

A major lesson from this research is that two sensors can show strong agreement at one analytical scale while displaying meaningful differences at another.

Therefore, a calibration or comparison method should not be assumed to work equally well at:

- Individual-pixel scale.
- Fire-cluster scale.
- Regional scale.
- Continental scale.
- Global scale.

#### Relevance to Our Project

This research supports the need to evaluate cross-sensor differences at multiple spatial scales.

It also supports the inclusion of:

- Viewing geometry.
- Spatial aggregation.
- FRP bias.
- Regional comparisons.
- Seasonal sensitivity analysis.

A single global correction factor is unlikely to describe every geographical and analytical situation adequately.

### 4.4.3 Key Research Paper 5

**Intercomparison of MODIS AQUA and VIIRS I-Band Fires and Emissions in an Agricultural Landscape—Implications for Air Pollution Research**

Authors: Krishna Vadrevu and Kristofer Lasko.

Publication: 2018.

Journal: Remote Sensing, Volume 10, Issue 7, Article 978.

DOI: [https://doi.org/10.3390/rs10070978](https://doi.org/10.3390/rs10070978)

#### Research Objective

This research compared MODIS Aqua and VIIRS 375-m fire observations in the agricultural landscape of Punjab, India.

It also investigated differences in estimated particulate-matter emissions using satellite-based and other approaches.

The study used:

- MODIS 1-km active-fire observations.
- VIIRS 375-m active-fire observations.
- FRP-based emission estimates.
- The Global Fire Emissions Database (GFED).
- Agricultural census information.

#### Major Findings

The study reported that:

- VIIRS detected approximately 4.8 times as many fire detections as the combined MODIS Terra and Aqua observations in the analysed period.
- VIIRS detected more fires than Aqua MODIS.
- The mean monthly FRP from Aqua MODIS was higher than the mean VIIRS FRP in the study.
- The sum of VIIRS FRP was higher than the MODIS sum because VIIRS detected more fire pixels.
- Monthly MODIS and VIIRS FRP values showed a strong correlation in the selected agricultural landscape.

#### Scientific Importance

This paper is particularly relevant because it examines agricultural burning in Punjab, India.

It demonstrates why raw fire counts and mean FRP must be interpreted separately.

A sensor can report more fire pixels while the average FRP per pixel is lower.

The study also shows why FRP comparisons can produce different conclusions depending on whether the analysis considers:

- Mean FRP.
- Total FRP.
- Monthly FRP.
- Individual detection records.
- Aggregated geographical areas.

#### Relevance to Our Project

This study provides a valuable Indian reference case for understanding cross-sensor differences.

It supports the need to evaluate:

- Agricultural and forest-fire environments separately.
- Raw detection counts and FRP separately.
- Mean and total FRP separately.
- Regional and seasonal differences.

The reported 4.8 factor is specific to that study's data, period and geographical setting. It must not be adopted as a universal MODIS-to-VIIRS conversion coefficient.

### 4.4.4 Key Research Paper 6

**Assessing the Performance of MODIS and VIIRS Active Fire Products in the Monitoring of Wildfires: A Case Study in Turkey**

Author: Kadir Alperen Coskuner.

Publication: 2022.

Journal: iForest, Volume 15, Pages 85–94.

DOI: [https://doi.org/10.3832/ifor3754-015](https://doi.org/10.3832/ifor3754-015)

#### Research Objective

The study evaluated MODIS and VIIRS active-fire products against a ground-based fire database in Turkey.

It considered:

- Five land-cover categories.
- Different fire-size classes.
- MODIS MCD14ML.
- VIIRS VNP14IMG.
- Ground-based fire records from 2015 to 2019.

#### Major Findings

The study found that the detection performance of both products varied with land-cover type and fire size.

The probability of detecting fires generally increased as fire size increased.

It also identified limitations in using satellite hotspot products to represent all real-world wildfire events.

#### Scientific Importance

This research highlights that satellite detection performance is dependent on geographical and environmental conditions.

A methodology developed for one landscape should not automatically be assumed to work equally well in another.

#### Relevance to Our Project

This study supports the need for testing the proposed matching approach in different regions and fire environments.

It also reinforces the importance of independent reference information when evaluating whether a candidate association is plausible.

---

## 4.5 FRP Observation Operators

### 4.5.1 Why Is FRP Harmonization Necessary?

Fire Radiative Power is an important measurement for satellite-based fire monitoring.

However, MODIS and VIIRS do not retrieve FRP under identical observational conditions.

Differences may result from:

- Pixel size and area.
- Viewing geometry.
- Daytime and nighttime conditions.
- Sensor sensitivity.
- Detection algorithms.
- Cloud obstruction.
- Atmospheric transmission.
- Different satellite acquisition times.

As a result, equal physical burning activity does not necessarily produce equal retrieved FRP values.

A direct comparison of raw FRP measurements may therefore mix genuine fire variability with differences caused by the instruments and their observation conditions.

### 4.5.2 What Is an Observation Operator?

An observation operator is a mathematical method that describes how an underlying physical quantity would be represented by a particular observation system.

In simple terms:

Imagine that a physical fire has a certain radiative power.

Would MODIS necessarily detect all of that signal?

Would VIIRS report the same value?

Not necessarily.

An observation operator helps estimate how a measurement would appear when observed through the characteristics and limitations of a particular sensor.

It can account for:

- Instrument-specific detection limits.
- Pixel area.
- Observation geometry.
- Day/night conditions.
- Valid observation coverage.

An important distinction is that an observation operator is not automatically a direct conversion formula between two sensor measurements.

It models the relationship between an underlying or model-predicted quantity and what an observing instrument can detect and report.

### 4.5.3 Key Research Paper 7

**Observation Operator and Detection Limits for MODIS and VIIRS Fire Radiative Power Products**

Authors: Mikhail Sofiev and Rostislav Kouznetsov.

Publication: 26 October 2026.

Journal: Geoscientific Model Development, Volume 19, Pages 10123–10142.

DOI: [https://doi.org/10.5194/gmd-19-10123-2026](https://doi.org/10.5194/gmd-19-10123-2026)

#### Research Objective

The study investigates the detection limitations of MODIS and VIIRS FRP products and develops mathematical observation operators for comparing their measurements.

It considers both:

- Individual satellite-pixel retrievals.
- FRP values aggregated onto larger spatial grids.

#### Major Contributions

**1. Pixel-level detection limits**

The researchers investigate how minimum detectable FRP changes with observation-pixel area.

The detection limit is related to:

- Sensor type.
- Pixel area.
- Day/night conditions.
- Retrieval characteristics.

The study models the detection threshold as a function of pixel area using sensor-specific coefficients.

**2. Pixel-level observation operators**

The paper develops mathematical functions that represent the effect of an instrument's detection sensitivity on an underlying FRP value.

The resulting operator estimates the FRP that would be reported through the selected sensor's observation characteristics.

**3. Grid-level observation operators**

The researchers extend the analysis to larger geographical cells.

At this scale, detection probability depends not only on individual pixel characteristics but also on:

- The distribution of fire power within the grid cell.
- The contribution of the strongest fire pixel.
- The fraction of the cell with usable observation information.
- Cloud-related missing observations.

**4. Cross-sensor comparison**

The paper demonstrates a symmetric approach to projecting MODIS FRP through VIIRS observation characteristics and VIIRS FRP through MODIS observation characteristics.

This allows the resulting measurements to be compared in a more consistent observational framework.

#### Important Results

The authors report that the minimum detectable FRP depends strongly on pixel size and day/night conditions.

Their results show lower detection limits for VIIRS than MODIS under several comparable nighttime conditions.

The study also demonstrates that cloud obscuration can substantially reduce the probability of observing a fire, including cases involving relatively powerful fires.

Its global analysis reports large geographical differences in detection probability.

These numerical results are specific to the products, processing assumptions and analysis described in the paper. They should not be treated as universal limits for every satellite pixel or geographical region.

#### Scientific Importance

This paper is especially important because it connects two problems:

1. Differences in sensor sensitivity and FRP retrieval.
2. The probability that an observation will actually be available and usable.

It provides a scientifically developed method rather than relying on arbitrary multiplication factors or a simple linear calibration between sensors.

#### Relevance to Our Project

This paper should be one of the principal methodological references for our FRP-comparison research.

The implementation should investigate:

- The pixel-level observation operator.
- The grid-level observation operator.
- Sensor-specific detection-limit coefficients.
- Day/night effects.
- Pixel area and scan position.
- Cloud and missing-observation treatment.
- Overpass-time differences.

A public implementation and associated data are also available through the FRP_OOp repository and Zenodo archive.

Repository: [https://github.com/fmidev/FRP_OOp](https://github.com/fmidev/FRP_OOp)

Zenodo: [https://doi.org/10.5281/ZENODO.18339604](https://doi.org/10.5281/ZENODO.18339604)

The repository's actual requirements and software licence must be reviewed before integrating its code into the project.

### 4.5.4 Understanding the Observation-Operator Concept

The idea can be represented as:

```
       UNDERLYING FIRE ACTIVITY
                 |
                 v
        MODELLED OR REFERENCE
             FRP VALUE
                 |
           +-----+-----+
           |           |
           v           v
     MODIS OOp      VIIRS OOp
           |           |
           v           v
      MODIS-LIKE   VIIRS-LIKE
       OBSERVED      OBSERVED
          FRP          FRP
           |           |
           +-----+-----+
                 |
                 v
         CROSS-SENSOR
           COMPARISON
```

The objective is to compare measurements under explicitly modelled observational conditions rather than pretending the instruments are identical.

### 4.5.5 What Should Not Be Done?

An observation operator should not be confused with:

- A universal MODIS-to-VIIRS multiplication factor.
- An arbitrary regression equation.
- A simple average of the two sensors' FRP values.
- A method for recovering fires completely hidden by cloud.
- Proof that two satellite detections represent the same physical fire.

The method requires product-specific inputs, quality information, geometrical information and careful validation.

### **4.5.6 Retrieval of Biomass Combustion Rates and Totals from Fire Radiative Power Observations**

Authors: Martin J. Wooster, Geoffrey Roberts, Gareth L. W. Perry and Yoram J. Kaufman.

Publication: 2005.

Journal: Journal of Geophysical Research: Atmospheres, Volume 110, D24311.

DOI: [https://doi.org/10.1029/2005JD006318](https://doi.org/10.1029/2005JD006318)

**Research Objective**

This research investigates the relationship between Fire Radiative Power (FRP) and the rate at which biomass is consumed during vegetation fires.

The central idea is that the radiative energy released by a fire is related to the amount of biomass being consumed. Consequently, satellite-derived FRP observations can provide information about combustion rates and support estimates of total biomass consumption.

**Main Scientific Concept**

FRP measures the rate of radiative-energy release during combustion.

The study establishes a relationship between FRP and the biomass combustion rate through an experimentally supported radiative-energy-based approach.

A central relationship is:

Biomass combustion rate ∝ FRP

The proportionality depends on an appropriate physical conversion factor and assumptions about the relationship between radiative energy and consumed biomass.

By integrating the combustion rate over time, it is possible to estimate the total biomass consumed during a fire.

**Scientific Importance**

Traditional fire monitoring often focuses on the number and geographical location of detected hotspots.

However, detection counts alone do not describe how much biomass is being consumed.

Two regions may have similar numbers of hotspot detections but very different combustion activity.

FRP provides a measurement that can help investigate this difference.

The research establishes an important scientific connection between satellite fire observations and biomass-burning emissions research.

**Relevance to the Present Research**

This paper provides the scientific foundation for treating FRP as more than a supplementary attribute of a hotspot record.

It supports the inclusion of FRP-based measurements in regional burning-activity analysis.

For the proposed framework, it is particularly important to distinguish:

- Number of satellite fire detections.
- Retrieved FRP at an observation time.
- Integrated FRE over a time interval.
- Estimated biomass consumption over a fire's duration.

These quantities must not be treated as interchangeable.

The study also reinforces why raw FRP observations from MODIS and VIIRS must be handled carefully before deriving combined biomass-consumption or emissions estimates.

**Implications for Further Research**

FRP-based biomass-consumption estimation may be considered a future application of the harmonized observation record.

However, estimating biomass consumption from satellite FRP requires appropriate conversion assumptions, temporal coverage and uncertainty treatment. It should not be presented as a direct output of the current system unless those calculations are implemented and validated.

### **4.5.7 A Method to Derive Smoke Emission Rates from MODIS Fire Radiative Energy Measurements**

Authors: Krishna M. Ichoku and Yoram J. Kaufman.

Publication: 2005.

Journal: IEEE Transactions on Geoscience and Remote Sensing, Volume 43, Issue 11.

DOI: [https://doi.org/10.1109/TGRS.2005.857328](https://doi.org/10.1109/TGRS.2005.857328)

**Research Objective**

This research investigates how satellite-derived Fire Radiative Energy (FRE) measurements can be used to estimate smoke emissions from biomass-burning events.

The study builds on the relationship between radiative energy released during combustion and the amount of biomass consumed.

It uses MODIS fire observations to investigate the derivation of emission rates for smoke-related atmospheric constituents.

**Main Scientific Concept**

FRP represents the instantaneous rate of radiative-energy release, while FRE represents radiative energy accumulated over an interval.

Mathematically:

FRE = Integral of FRP over time

The study uses FRE-related information to estimate biomass consumption and subsequently derive emission rates using suitable emission factors.

The general scientific relationship can be represented as:

Satellite FRP observations

↓

Temporal integration

↓

Fire Radiative Energy

↓

Estimated biomass consumption

↓

Application of emission factors

↓

Estimated smoke emissions

**Scientific Importance**

This research demonstrates how active-fire observations can support environmental analysis beyond identifying the location of burning activity.

Satellite fire measurements can contribute to estimating:

- Biomass consumption.
- Smoke emission rates.
- Atmospheric particulate emissions.
- Fire-related contributions to air pollution.

The paper also highlights the importance of temporal information because FRE depends on the evolution of FRP over a period rather than a single observation.

**Relevance to the Present Research**

The study is useful for understanding the scientific applications of FRP and FRE and for establishing the distinction between an instantaneous fire measurement and an accumulated energy estimate.

For the proposed framework, it supports preserving:

- Original FRP measurements.
- Acquisition timestamps.
- Sensor-specific observation information.
- The temporal gaps between satellite observations.

A future extension could investigate using harmonized fire observations to support FRP integration and subsequent biomass-burning or emissions estimation.

**Limitations for the Current Scope**

The present project primarily focuses on harmonizing MODIS and VIIRS active-fire observations and developing historical burning-activity summaries.

Smoke-emission estimation is not a direct objective of the current implementation.

Reliable FRE and emissions calculations would require appropriate temporal reconstruction, biomass-consumption assumptions and pollutant-specific emission factors.

Therefore, this study should be included as an important scientific foundation and future research direction rather than used to claim that the current system calculates smoke emissions.

---

## 4.6 Detection Limits and Observation Opportunity

### 4.6.1 What Are Detection Limits?

A detection limit describes the conditions under which an instrument and algorithm are able to identify a fire signal.

A small fire may exist but remain undetected because its contribution to the measured pixel signal is insufficient.

The detection limit can depend on:

- Fire size.
- Fire radiative power.
- Pixel area.
- Background temperature.
- Day/night conditions.
- Viewing angle.
- Atmospheric conditions.
- Instrument sensitivity.

The existence of a detection limit means that satellite hotspot products are incomplete representations of all fires occurring on the ground.

### 4.6.2 What Are Omission and Commission Errors?

**Omission error**

A fire exists, but the satellite product does not report it.

For example, a small fire may be present within a large pixel but remain below the sensor's detection sensitivity.

**Commission error**

The satellite reports a fire detection when the reference evidence does not support that classification.

For example, an unusual thermal signal may be caused by a non-fire heat source or another interfering condition.

Both error types are important when evaluating the reliability of active-fire products.

### 4.6.3 Why Observation Opportunity Is Important

Suppose VIIRS detects a hotspot in a geographical area, but MODIS does not report one.

It is tempting to conclude that MODIS missed the fire.

However, several situations are possible:

1. MODIS did not cover the area.
2. MODIS covered the area, but the pixel was cloud-obscured.
3. MODIS covered the area, but the retrieval was invalid.
4. MODIS had a usable observation but did not detect a fire.
5. MODIS detected the signal but the reported pixel did not satisfy the product's fire-classification criteria.

These situations should not be treated as equivalent.

Observation opportunity is the information required to establish whether a sensor had a usable chance to observe and potentially detect fire in a particular area and at a particular time.

### 4.6.4 Observation Opportunity in the 2026 FRP Operator Study

Sofiev and Kouznetsov explicitly distinguish pixel states such as:

- Missing data.
- Cloud.
- Sun glint.
- Non-fire.
- Fire.

Areas outside the satellite swath are treated as missing.

For grid-level analysis, they also calculate the fraction of a grid cell that contains usable retrieval information.

This allows the detection-limit model to reflect partial coverage and cloud-related limitations.

The study therefore provides strong scientific support for representing observation opportunity explicitly rather than treating every location without a hotspot as a non-fire observation.

### 4.6.5 Why Is This Important for Long-Term Analysis?

Suppose a historical burning-activity calendar shows zero detections in a particular month.

Does this mean the area had no burning activity?

Not necessarily.

Possible reasons include:

- No satellite coverage during relevant periods.
- High cloud coverage.
- Missing or invalid observations.
- Detection limitations.
- Valid observations without fire detections.

Without observation-opportunity information, the calendar could incorrectly represent missing information as zero fire activity.

### 4.6.6 Implications for the Project

Observation opportunity should be treated as a separate scientific data layer.

It should retain:

- Sensor and platform.
- Acquisition time.
- Geographic footprint.
- Original quality information.
- Observation state.
- Source granule.
- Product and collection.

This information can later be used to produce coverage-aware historical activity summaries.

The four important states for an initial implementation are:

| State | Interpretation |
| --- | --- |
| Not covered | The satellite did not observe the relevant area |
| Covered but unusable | Observation conditions or quality prevent a reliable interpretation |
| Observed; no fire detected | A usable observation exists, but the algorithm reported no fire |
| Fire detected | The algorithm reported an active-fire observation |

These states must be decoded from the relevant product's masks and quality information. They should not be inferred only from the absence of a row in a hotspot CSV.

---

## 4.7 Existing Tools and Research Implementations

Previous research has produced several datasets, software tools and scientific implementations relevant to the project.

They serve different purposes. Some focus on data distribution, some on FRP-based emissions, others on spatial clustering or interactive fire analysis.

Understanding these systems helps identify what can be reused and what still needs to be developed.

### 4.7.1 NASA FIRMS

Website: [https://firms.modaps.eosdis.nasa.gov/](https://firms.modaps.eosdis.nasa.gov/)

FIRMS is NASA's Fire Information for Resource Management System.

It provides access to satellite-based active-fire information, including MODIS and VIIRS observations.

Important capabilities include:

- Interactive hotspot maps.
- Historical fire records.
- CSV downloads.
- Shapefile and KML downloads.
- APIs and map services.
- Near-real-time fire information.

**What it provides:** Convenient access and visualization of detected fire locations.

**What it does not automatically provide:** A complete pixel-level observation-opportunity layer from the hotspot CSV records alone.

FIRMS should be considered a data-distribution resource rather than a complete cross-sensor harmonization methodology.

### 4.7.2 FRP_OOp

Repository: [https://github.com/fmidev/FRP_OOp](https://github.com/fmidev/FRP_OOp)

Reference paper: Sofiev and Kouznetsov (2026).

FRP_OOp provides code associated with the MODIS–VIIRS FRP observation-operator research.

Its purpose is to implement the mathematical observation-operator approach described in the research paper.

**What can be learned:**

- Detection-limit calculation.
- Sensor-specific FRP observation operators.
- Pixel-level and grid-level calculations.
- Treatment of missing observations.
- Cross-sensor FRP comparison.

**Potential limitation for integration:**

Its implementation has scientific and software dependencies that may require adaptation before it can be integrated directly into a separate Python backend.

Its licence and code dependencies must be examined before incorporating or modifying it.

**Relevance:** This is the most directly relevant existing scientific codebase for the FRP-comparison component.

### 4.7.3 MODIS-VIIRS-fires

Repository: [https://github.com/meredithfranklin/MODIS-VIIRS-fires](https://github.com/meredithfranklin/MODIS-VIIRS-fires)

Associated paper:

Franklin, M., Yin, X., Korpak, A., Blanc, P. D., Koutrakis, P. and Garshick, E. (2025). *Exposures to Combustion Sources Near Military Operations in Iraq and Afghanistan Using Satellite Observations.*

DOI: [https://doi.org/10.1038/s41370-025-00804-z](https://doi.org/10.1038/s41370-025-00804-z)

#### Purpose

The repository processes MODIS and VIIRS fire detections to investigate persistent combustion sources such as:

- Gas flares.
- Burn pits.
- Wildfires.
- Other recurring combustion locations.

#### Methodology

The implementation uses:

- FIRMS fire-detection records.
- Spatial coordinate transformation.
- Local projected coordinate systems.
- HDBSCAN clustering.
- Multi-year spatial analysis.

HDBSCAN stands for Hierarchical Density-Based Spatial Clustering of Applications with Noise.

It identifies dense groups of observations while allowing isolated observations to remain unclustered.

#### What Can Be Learned?

The repository provides useful ideas for:

- Multi-sensor data handling.
- Geographic coordinate transformations.
- Persistent combustion-source analysis.
- Clustering sensitivity.
- Processing large observation datasets.

#### Important Scientific Distinction

Clustering persistent sources is not the same as matching MODIS and VIIRS observations.

These are two different questions:

1. Are two satellite observations potentially related across sensors?
2. Do many observations over time represent a persistent combustion source?

HDBSCAN is particularly relevant to the second question.

It should not replace footprint-aware cross-sensor candidate association.

### 4.7.4 FireFinder

Repository: [https://github.com/JaminB/FireFinder](https://github.com/JaminB/FireFinder)

#### Purpose

FireFinder is a small software implementation that processes NASA FIRMS CSV records and generates geographically filtered and merged fire-location outputs.

Its workflow includes:

- Downloading FIRMS CSV files.
- Filtering observations by a geographical bounding box.
- Grouping nearby coordinates through a fuzzy-coordinate hash.
- Exporting results as GeoJSON.

#### What Can Be Learned?

The useful ideas include:

- Configurable geographical filtering.
- Automated FIRMS data retrieval.
- Download and caching workflows.
- GeoJSON export.
- Simple map-ready spatial outputs.

#### Limitations

A review of the repository's implementation identified several issues relevant to scientific reuse:

1. Coordinate rounding is not equivalent to actual distance-based matching.
2. The matching process does not provide a reliable physical footprint comparison.
3. It does not implement appropriate temporal matching as part of its merging procedure.
4. Important original attributes are not all retained in the final GeoJSON properties.
5. Coordinate precision based on rounding is not a consistent physical distance threshold.

#### Relevance

Its ingestion, geographical filtering and export ideas are useful references.

Its coordinate-merging approach should not be used as the scientific matching method.

### 4.7.5 FireChronicle

Repository: [https://github.com/arifinrupom22/FireChronicle](https://github.com/arifinrupom22/FireChronicle)

FireChronicle is an existing web application built around MODIS–VIIRS hotspot analysis.

Its documented features include:

- NASA FIRMS CSV import.
- Common data normalization.
- Interactive hotspot maps.
- Daily timelines.
- Burning-activity calendars.
- Sensor comparisons.
- Approximate candidate matching.
- Data-quality summaries.
- CSV and metadata exports.

#### What Can Be Learned?

This repository is useful for understanding:

- User-interface structure.
- Interactive map design.
- Data import validation.
- Sensor identity preservation.
- Historical activity visualization.
- Export and provenance design.

Its documentation explicitly warns that approximate cross-sensor matches are not confirmed duplicate detections.

#### Limitation

The documented matching method uses configurable distance and time thresholds on point observations. It should not be assumed to provide full Level-2 pixel-footprint matching or a complete swath-derived observation-opportunity analysis.

**Relevance:** It is a useful application-design reference, but its documented workflow is not a replacement for the more detailed scientific processing proposed here.

### 4.7.6 Global Fire Assimilation System (GFAS)

Provider: European Centre for Medium-Range Weather Forecasts (ECMWF).

Website: [https://www.ecmwf.int/en/forecasts/datasets/cams-global-biomass-burning-emissions-based-fire-radiative-power-gfas](https://www.ecmwf.int/en/forecasts/datasets/cams-global-biomass-burning-emissions-based-fire-radiative-power-gfas)

GFAS uses satellite-derived FRP observations to estimate biomass-burning emissions.

Its processing converts FRP into estimated dry matter consumed and then applies emission factors to estimate emissions of atmospheric pollutants and gases.

Its outputs include:

- FRP.
- Dry matter burnt.
- Biomass-burning emissions.
- Smoke-plume injection-height information.

#### Relevance

GFAS demonstrates how FRP observations can be used in environmental modelling and emissions research.

It is useful as a reference for understanding the scientific applications of FRP.

However, GFAS is an emissions-estimation system, not a direct MODIS–VIIRS pixel-level harmonization or candidate-matching engine.

### 4.7.7 Global Fire Emissions Database (GFED)

GFED is a global fire-emissions database.

It combines satellite-derived burned-area information with estimates of:

- Fuel consumption.
- Vegetation productivity.
- Combustion completeness.
- Emission factors.

Its outputs support research on biomass burning and its atmospheric impacts.

#### Relevance

GFED can provide contextual information for regional fire-emissions analysis.

However, it should not be treated as a direct source of individual MODIS–VIIRS active-fire candidate relationships.

### 4.7.8 ESA Fire Climate Change Initiative (Fire_cci)

Website: [https://climate.esa.int/en/projects/fire/](https://climate.esa.int/en/projects/fire/)

Fire_cci provides satellite-derived burned-area products and supporting research data.

The MODIS Fire_cci product is particularly relevant for studying historical burned patterns.

#### Relevance

Fire_cci can provide supporting information for:

- Historical burned-area comparisons.
- Regional fire-season analysis.
- Independent contextual analysis of burning patterns.

However, burned-area products and active-fire products measure different things. Fire_cci should not be substituted for MODIS or VIIRS active-fire observations.

### 4.7.9 Summary of Existing Tools

| Tool or dataset | Primary purpose | Relevant use | Does it replace our main methodology? |
| --- | --- | --- | --- |
| NASA FIRMS | Active-fire data distribution | Source-data retrieval | No |
| FRP_OOp | FRP observation operators | Scientific FRP comparison | No; supports one component |
| MODIS-VIIRS-fires | Persistent-source clustering | Long-term source analysis | No |
| FireFinder | Hotspot filtering and export | Ingestion and geospatial export ideas | No |
| FireChronicle | Interactive hotspot analysis | Dashboard and application design | No |
| GFAS | Biomass-burning emissions | FRP-based emissions research | No |
| GFED | Fire-emissions database | Long-term emissions context | No |
| Fire_cci | Burned-area mapping | Supporting historical analysis | No |

### 4.7.10 Kiln Watch — MODIS–VIIRS Harmonization and Burning-Activity Calendar

Repository: [https://github.com/Aalvee-Aarham/kiln-watch](https://github.com/Aalvee-Aarham/kiln-watch)

Project: Kiln Watch

Event: NASA Space Apps Challenge 2026

#### Overview

Kiln Watch is a competing implementation of the MODIS–VIIRS Harmonization of Hot Spots challenge.

Its primary objective is to create a comparable historical burning-activity record using NASA FIRMS observations and display the result through an interactive burning-activity calendar.

The repository describes a system that investigates the discontinuity in satellite fire records associated with the introduction of VIIRS in 2012.

It also includes an AI-assisted interface and additional analysis focused on agricultural burning and brick-kiln activity.

#### Main Methodology

The documented methodology consists of four main stages.

**1. Cross-sensor temporal comparison**

The project identifies periods and geographical areas in which MODIS and VIIRS observations overlap.

It uses these observations to investigate the differences between the two satellite records.

**2. Regional and seasonal statistical calibration**

The project estimates relationships between MODIS and VIIRS detection records using region- and month-dependent factors.

It considers differences such as daytime and nighttime observations.

**3. Cloud-related adjustment**

The system uses cloud-free land observations to account for differences in satellite observation opportunities.

This is important because cloud-obscured locations should not be interpreted as ordinary non-fire observations.

**4. Uncertainty estimation**

The project uses season-based bootstrap resampling to generate uncertainty intervals for its harmonized results.

This helps communicate the statistical variability of the resulting activity estimates.

#### Main Features

The repository documents the following features:

- Historical burning-activity calendar.
- Multi-decadal fire climatology.
- MODIS–VIIRS sensor-transition analysis.
- Regional burning-season identification.
- Unusual burning-activity detection.
- Near-real-time FIRMS updates.
- AI-assisted question answering.
- Exportable historical data.
- Additional analysis of crop-burning windows and brick-kiln seasons.

#### Reported Experimental Results

The README reports the following results from its own experiments:

| Evaluation | Reported result |
| --- | --- |
| Raw VIIRS-to-MODIS comparison on selected district-months | 4.4× |
| Adjusted comparison | 1.04× |
| Raw Lin's concordance | 0.62 |
| Adjusted Lin's concordance | 0.98 |
| Reduction in the artificial 2012 transition jump | 97% |

These are repository-reported results, not independently reproduced findings.

The project also identifies limitations in its validation, including an uncertainty-interval test that did not pass its stated acceptance range.

Its README states that the international expansion is still in progress and that the calibration developed for Bangladesh is not automatically reused in other countries.

#### What Can Be Learned?

Kiln Watch provides several important ideas for the present research:

1. Regional statistical harmonization can be an alternative to direct pixel-to-pixel matching for historical aggregate activity analysis.
2. Cloud-free observation coverage can be incorporated into historical burning-activity calculations.
3. Uncertainty intervals make the statistical adjustment more transparent.
4. A sensor-transition diagnostic can help explain discontinuities in long-term fire records.
5. The calendar can be designed around seasonal patterns and unusual activity rather than only displaying raw detection points.
6. Every harmonized value should be linked to its source data and the method used to calculate it.

#### Scientific Considerations

Kiln Watch uses a statistical exchange-rate approach between overlapping observations. This differs from the footprint-aware candidate-association approach proposed for the present research.

These methods answer related but different questions.

The statistical approach investigates how sensor-specific aggregate records can be represented on a common historical scale.

Footprint-aware association investigates which individual MODIS and VIIRS observations may be spatially and temporally related.

The two approaches should not be treated as interchangeable.

The repository's use of cloud-free land fractions is relevant to observation opportunity, but a daily cloud-free area summary does not automatically establish that two individual pixel observations had equivalent valid observation conditions.

#### Relevance to the Present Research

Kiln Watch is an important competing approach for the historical burning-activity calendar and sensor-transition problem.

Its methodology provides a reference for designing:

- Statistical cross-sensor comparisons.
- Seasonal calibration.
- Cloud-aware activity normalization.
- Bootstrap uncertainty intervals.
- Historical anomaly analysis.

Its assumptions and results should be studied and compared with our proposed methodology using consistent datasets and independent evaluation.

Repository: [https://github.com/Aalvee-Aarham/kiln-watch](https://github.com/Aalvee-Aarham/kiln-watch)

### **4.7.11 Pyro-Harmony — Sensor-Transition Harmonization and Fire Intelligence Platform**

Repository: [https://github.com/hrishi25-spec/NASA-Space-App-Challenge](https://github.com/hrishi25-spec/NASA-Space-App-Challenge)

Project: Pyro-Harmony

Event: NASA Space Apps Challenge 2026

**Overview**

Pyro-Harmony is another implementation of the MODIS–VIIRS Harmonization of Hot Spots challenge.

It aims to combine MODIS and VIIRS active-fire observations into a comparable daily burning-activity record.

The project focuses on the artificial discontinuity in fire counts associated with the transition from MODIS to the higher-resolution VIIRS active-fire product.

Its application combines historical fire analysis, hotspot clustering, anomaly detection and a fire-management briefing interface.

**Main Methodology**

The repository documents four principal components.

**1. Multi-decadal burning-activity climatology**

The project produces day-of-year activity summaries and percentile envelopes to describe seasonal burning patterns.

It uses historical records to identify typical fire seasons, periods of high activity and unusual observations.

**2. Sensor-transition adjustment**

The application investigates the difference between MODIS and VIIRS hotspot counts during their overlapping observation periods.

It uses cross-sensor statistical rescaling to reduce the apparent increase in detections associated with the introduction of VIIRS.

**3. Live FIRMS ingestion and clustering**

The project imports near-real-time hotspot information and uses DBSCAN to group geographically close observations.

It aims to represent groups of detections as spatially meaningful fire zones.

**4. Incident Commander briefing**

The application generates structured summaries based on burning activity, unusual periods, geographical context and selected threat indicators.

**Additional Methodological Features**

The repository also documents:

- Equivalent Standard Fire Pixels (ESFP).
- A Fire Intensity Indicator based on FRP and ESFP.
- Day-of-year climatology.
- Z-score-based anomaly indicators.
- Biome-related stratification.
- Forecasting experiments.
- Downloadable reports.

**What Can Be Learned?**

The project is useful for examining several implementation ideas.

1. A multi-decadal calendar can help distinguish normal seasonal activity from unusual periods.
2. Statistical adjustment can make a sensor-transition discontinuity visible and measurable.
3. DBSCAN can help convert dense hotspot point clouds into spatial clusters.
4. A fire-management briefing can make analytical results more accessible to non-specialist users.
5. Reporting the raw and adjusted series together improves transparency.

**Scientific Considerations**

The project documents a statistical harmonization method and uses an overlap-period relationship to adjust the daily observations.

This can be useful for an aggregate historical record, but it does not by itself establish which individual MODIS and VIIRS detections represent the same physical burning activity.

Its clustering algorithm also addresses the grouping of nearby hotspots rather than necessarily proving cross-sensor identity.

Similarly, a forecast or threat score must be independently validated before being interpreted as an operational fire warning.

The project describes some forecasting and analytical outputs as demonstration or prototype capabilities and documents their validation limitations.

**Relevance to the Present Research**

Pyro-Harmony provides a valuable reference for:

- Sensor-transition diagnostics.
- Historical climatology.
- DBSCAN-based spatial grouping.
- Fire-management visualization.
- Structured reporting.
- Evaluation and software testing.

Its statistical rescaling and clustering components can be used as comparative baselines when evaluating the proposed footprint-aware and observation-aware methodology.

Repository: [https://github.com/hrishi25-spec/NASA-Space-App-Challenge](https://github.com/hrishi25-spec/NASA-Space-App-Challenge)

### **4.7.12 SILAM Python 3 Toolbox — Scientific Processing and Model Integration**

Repository: [https://github.com/fmidev/SILAM_python_3_toolbox](https://github.com/fmidev/SILAM_python_3_toolbox)

Organisation: Finnish Meteorological Institute (FMI).

**Overview**

The SILAM Python 3 Toolbox is a scientific software repository associated with the System for Integrated modeLling of Atmospheric coMposition (SILAM).

SILAM is an atmospheric composition modelling system used for investigating atmospheric processes, including the transport and dispersion of pollutants.

The toolbox provides Python utilities associated with SILAM workflows and related scientific data processing.

It is important to distinguish this repository from an active-fire detection algorithm or a standalone MODIS–VIIRS harmonization system.

**Potential Scientific Relevance**

The toolbox is relevant to the broader environmental-modelling context of biomass burning and atmospheric emissions.

It may provide useful scientific software components and conventions for:

- Handling atmospheric modelling data.
- Working with scientific arrays and gridded datasets.
- Supporting data-processing workflows.
- Connecting observational information with atmospheric modelling systems.

**Relationship to FRP Observation Operators**

The toolbox is relevant to investigate because the FRP observation-operator implementation is associated with the SILAM scientific software environment.

The FRP_OOp repository describes dependencies involving SILAM and Python/Fortran integration.

However, the SILAM Python toolbox and FRP_OOp should be treated as separate software repositories with different responsibilities.

The existence of the toolbox does not establish that it independently implements the MODIS–VIIRS FRP observation operators.

**What Can Be Learned?**

The repository may be useful for understanding:

- Scientific Python environment requirements.
- Integration with established atmospheric-modelling software.
- Handling of multidimensional scientific data.
- The software dependencies of the FRP observation-operator implementation.

**Relevance to the Present Research**

The toolbox is a supporting software reference rather than a primary scientific methodology.

Its main relevance is to understanding the computational environment and dependencies associated with advanced FRP and atmospheric-modelling workflows.

Before adopting any of its modules, the specific source files, dependencies, documentation and licence must be inspected.

The current project does not require a complete SILAM installation merely to perform basic MODIS–VIIRS ingestion, observation matching or historical calendar generation.

Repository: [https://github.com/fmidev/SILAM_python_3_toolbox](https://github.com/fmidev/SILAM_python_3_toolbox)

### 4.7.13 Comparative Review of Existing MODIS–VIIRS Harmonization Projects

The reviewed projects demonstrate that the MODIS–VIIRS harmonization challenge can be approached using different scientific and engineering strategies.

Kiln Watch and Pyro-Harmony focus primarily on constructing a comparable daily or regional burning-activity record through statistical adjustment and historical analysis.

Other implementations, such as FireChronicle, focus on interactive exploration and approximate hotspot associations.

The proposed footprint-aware methodology addresses a complementary problem: identifying possible relationships between individual cross-sensor observations while preserving the actual observation geometry and uncertainty.

#### Comparative Methodology

| Capability | Kiln Watch | Pyro-Harmony | Proposed framework |
| --- | --- | --- | --- |
| MODIS–VIIRS integration | Yes | Yes | Yes |
| Statistical sensor adjustment | Region/month/day-night calibration | Overlap-period statistical rescaling | To be investigated after native-observation analysis |
| Observation coverage | Cloud-free land fraction | Coverage-aware FIRMS analysis is documented in the broader workflow | Explicit Level-2 observation-opportunity states |
| Native pixel geometry | Not established by the reviewed README | ESFP/nadir-normalized footprint treatment documented | Actual or reconstructed pixel footprints |
| Individual cross-sensor associations | Same-place/day aggregate pairing | Hotspot grouping and statistical integration | Footprint and acquisition-time candidate associations |
| Many-to-many ambiguity | Not established by the reviewed README | Not established as the principal matching design | Explicitly preserved |
| FRP comparison | FRP-related activity indicators | FRP-based indicators | Raw and scientifically adjusted comparison |
| Uncertainty | Season-block bootstrap intervals | Forecast and statistical diagnostics | Candidate uncertainty and processing evidence |
| Historical calendar | Yes | Yes | Yes |
| Additional user-facing capabilities | Agricultural burning and kiln-season analysis | Climatology and incident briefing | Scientific evidence and uncertainty exploration |

The entries describe documented capabilities, not independently reproduced performance.

#### Key Differences

**1. Aggregate calibration versus observation-level association**

Kiln Watch and Pyro-Harmony demonstrate how statistical adjustments can improve the consistency of regional and temporal activity summaries.

The proposed framework investigates the underlying observation relationships before producing such summaries.

**2. Coverage correction versus observation-opportunity classification**

Cloud-free-area normalization can improve an aggregate activity comparison.

However, an aggregate clear-sky fraction does not necessarily establish whether a particular MODIS pixel and a particular VIIRS pixel had comparable observation conditions.

The proposed approach will retain spatially explicit opportunity evidence wherever the product data support it.

**3. Clustering versus cross-sensor matching**

DBSCAN and other clustering methods can group geographically close detections.

However, clustering does not automatically establish that observations from different sensors correspond to the same fire activity.

The proposed method separates candidate cross-sensor association from persistent-source clustering.

**4. Historical visualization versus scientific explainability**

Both competing projects demonstrate the value of a burning-activity calendar.

The proposed framework will place additional emphasis on showing which native observations, opportunity information, spatial evidence and processing rules contributed to each derived result.

#### Overall Research Position

The existing projects demonstrate that statistical harmonization, historical climatology, hotspot clustering and user-oriented fire calendars are active areas of development.

The proposed research will investigate how explicit observation-opportunity information and footprint-aware candidate association can complement these approaches.

Its value must be established through controlled comparison and independent evaluation rather than by assuming that a more complex method is automatically more accurate.

---

## 4.8 Research Gaps and Opportunities

The literature demonstrates that substantial work has already been conducted on MODIS and VIIRS fire detection, cross-sensor comparisons, FRP retrieval and fire-emissions analysis.

Therefore, the project should not claim that it is the first system to compare MODIS and VIIRS, develop FRP corrections or identify fire locations.

Instead, the opportunity is to develop and evaluate a reproducible processing framework that brings several important scientific capabilities together.

The following gaps are derived from the reviewed research and existing implementations. They are proposed project-specific research opportunities, not claims that no previous researcher has addressed these subjects.

### Research Gap 1 — Inconsistent Representation of Cross-Sensor Observations

MODIS and VIIRS use different data structures and observation characteristics.

Directly combining their detection records can introduce differences in field representation, confidence interpretation, product versions and measurement handling.

**Proposed response:**

Develop a source-preserving common observation model that standardizes essential information while retaining the original sensor-specific values and metadata.

### Research Gap 2 — Limited Use of Observation Opportunity in Basic Hotspot Workflows

Point-based hotspot datasets represent positive fire detections. They do not automatically provide the complete coverage and usable-observation information needed to classify all non-detection cases.

**Proposed response:**

Generate an explicit observation-opportunity layer using complete Level-2 swath information, fire masks, product-specific QA and geolocation data.

This will distinguish between missing coverage, unusable observations, valid non-detections and positive fire detections.

### Research Gap 3 — Centre-Distance Matching Does Not Fully Represent Pixel Geometry

Basic proximity methods compare the coordinates of two detections.

However, the actual ground footprints of satellite pixels may differ substantially in size and shape.

**Proposed response:**

Investigate a footprint-aware spatial-temporal association method using:

- Pixel footprint intersection.
- Intersection over Union.
- Smaller-footprint overlap.
- Boundary separation.
- Centre distance.
- Acquisition-time difference.

The method will preserve many-to-many candidate relationships and uncertainty.

### Research Gap 4 — Candidate Matching and Physical Event Identification Are Often Confused

A spatially close observation does not automatically represent the same physical fire.

Different observations may represent separate fires, separate parts of a large fire or repeated detections of a persistent source.

**Proposed response:**

Maintain separate representations for:

- Original satellite detection records.
- Cross-sensor candidate associations.
- Candidate event groups.
- Persistent combustion-source clusters.

This will prevent the application from presenting approximate matching results as confirmed physical fire counts.

### Research Gap 5 — FRP Comparisons Depend on Sensor and Observation Conditions

Research has demonstrated that MODIS and VIIRS FRP relationships vary by spatial scale, viewing geometry, fire type and other observation conditions.

Simple global conversion factors may therefore be unreliable.

**Proposed response:**

Investigate the published FRP observation-operator method, while preserving the original measurements and comparing results before and after any adjustment.

### Research Gap 6 — Different Spatial and Temporal Scales Can Produce Different Conclusions

A relationship observed between individual fire pixels may not be the same as one observed at a regional or global aggregation scale.

Similarly, different satellites may observe the same area at different stages of fire activity.

**Proposed response:**

Evaluate the framework at multiple spatial and temporal levels.

Retain actual acquisition times and test sensitivity to spatial and temporal matching parameters.

### Research Gap 7 — Independent Validation Is Essential

Agreement between two satellite products does not automatically prove accuracy.

Both sensors may miss the same fire or produce similarly misleading observations.

**Proposed response:**

Use suitable independent reference observations, including higher-resolution satellite imagery and available ground-based information, to evaluate selected candidate relationships.

Reference data must be assessed for acquisition-time mismatch, cloud cover, spatial resolution and its own detection limitations.

### Research Gap 8 — Scientific Processing and User-Facing Interpretation Need to Be Connected

Scientific processing outputs can be difficult for non-specialist users to interpret.

A simple hotspot map does not explain the quality, coverage and uncertainty behind its data.

**Proposed response:**

Develop an interactive application connecting:

- Native satellite observations.
- Observation coverage.
- Candidate associations.
- Sensor-specific FRP comparisons.
- Historical burning-activity summaries.
- Processing provenance and uncertainty.

### 4.8.1 Summary of Research Gaps

| Identified gap | Scientific or engineering issue | Proposed response |
| --- | --- | --- |
| Cross-sensor data representation | Different product structures and attributes | Source-preserving common schema |
| Missing observation information | Non-detection may be confused with no coverage | Observation-opportunity layer |
| Point-only matching | Pixel geometry is not fully represented | Footprint-aware matching |
| Ambiguous fire identity | Candidate associations are not confirmed events | Separate candidate groups and event estimates |
| FRP differences | Detection limits and sensor characteristics vary | Published observation-operator approach |
| Scale and timing effects | Results vary by aggregation and acquisition time | Multi-scale analysis and sensitivity testing |
| Limited reference validation | Inter-sensor agreement is not ground truth | Independent reference evaluation |
| Difficult scientific interpretation | Users cannot easily inspect derived evidence | Explainable research application |

---

## 4.9 Literature Synthesis: What Have We Learned?

The reviewed literature establishes several important principles.

**1. MODIS and VIIRS use contextual fire-detection methods.**

Their active-fire products are generated through algorithms that examine thermal signals, background conditions and quality information.

**2. Higher spatial resolution changes the number and representation of detections.**

The VIIRS 375-m product can represent fire activity with more individual pixels than the nominal 1-km MODIS product.

**3. Cross-sensor differences are not constant.**

FRP relationships and detection characteristics can vary with spatial scale, viewing geometry, fire type and observation conditions.

**4. A missing detection is not proof of no fire.**

Cloud obstruction, missing coverage and detection limits can produce omission errors.

**5. FRP needs sensor-aware interpretation.**

Published observation operators provide a scientifically motivated way to account for detection limits and observational characteristics.

**6. Clustering and cross-sensor matching are different tasks.**

Grouping persistent observations does not automatically establish that two individual MODIS and VIIRS records correspond to the same fire activity.

**7. Independent evaluation matters.**

A scientifically useful framework must demonstrate its performance rather than relying only on maps, synthetic test data or agreement between satellite products.

### Overall Research Direction

The reviewed literature suggests that the most valuable direction is to connect source-preserving data processing, observation-opportunity assessment, footprint-aware association, sensor-aware FRP comparison and reproducible historical analysis within one coherent system.

The contribution should be measured by whether this integration improves the interpretability and comparability of satellite-observed burning activity.

---

## 4.10 How the Reviewed Research Influences Our Methodology

| Research finding | Implication for the proposed method |
| --- | --- |
| MODIS uses contextual fire detection | Preserve MODIS detection and confidence information |
| VIIRS provides higher-resolution fire pixels | Account for multiple VIIRS candidates within a MODIS footprint |
| Pixel area varies with viewing geometry | Use actual or reconstructed ground footprints |
| FRP relationships change with scale | Report pixel-level and aggregated comparisons separately |
| Clouds and missing swath pixels affect detection | Develop an explicit observation-opportunity layer |
| FRP detection limits depend on sensor characteristics | Study published observation operators |
| Candidate grouping can be ambiguous | Preserve many-to-many relationships |
| Satellite agreement is not independent validation | Use suitable reference datasets |
| Existing tools solve different parts of the problem | Reuse proven ideas without copying unsuitable algorithms |

---

## 4.11 Recommended Literature-Reading Order

The following order is recommended for team members who need to understand the scientific foundation before implementing the processing pipeline.

| Priority | Research paper or resource | What to study |
| --- | --- | --- |
| 1 | Giglio et al. (2016), MODIS Collection 6 algorithm | Contextual detection, quality and confidence |
| 2 | Schroeder et al. (2014), VIIRS 375-m algorithm | VIIRS detection logic and pixel characteristics |
| 3 | Schroeder et al. (2008), MODIS validation | Omission and commission errors |
| 4 | Li et al. (2018), MODIS–VIIRS FRP comparison | Cross-sensor measurement differences |
| 5 | Vadrevu and Lasko (2018), Punjab comparison | Agricultural burning and India-specific comparison |
| 6 | Coskuner (2022), Turkey comparison | Regional and land-cover-dependent detection performance |
| 7 | Sofiev and Kouznetsov (2026), FRP observation operators | Detection limits, observation operators and coverage |
| 8 | Franklin et al. (2025), persistent combustion sources | Clustering and persistent-source analysis |

### Essential Product Documentation

In addition to research papers, the following technical documents should be read when working with actual satellite files:

1. MODIS Collection 6.1 Active Fire Product User Guide.
2. VIIRS Collection 2 375-m Active Fire Product User Guide.
3. MODIS Active Fire Algorithm Technical Background.
4. VIIRS Active Fire Algorithm Documentation.
5. FRP_OOp implementation and associated documentation.

Research papers explain the scientific principles, while product guides describe the precise data fields, masks, quality flags and processing details required for implementation.

---

## 4.12 References

### MODIS Active-Fire Research

[1] Giglio, L., Schroeder, W., and Justice, C. O. (2016). The Collection 6 MODIS Active Fire Detection Algorithm and Fire Products. *Remote Sensing of Environment*, 178, 31–41. [https://doi.org/10.1016/j.rse.2016.02.054](https://doi.org/10.1016/j.rse.2016.02.054)

[2] Schroeder, W., Prins, E., Giglio, L., Csiszar, I., Schmidt, C., Morisette, J., and Morton, D. (2008). Validation of GOES and MODIS Active Fire Detection Products Using ASTER and ETM+ Data. *Remote Sensing of Environment*, 112(5), 2711–2726. [https://doi.org/10.1016/j.rse.2008.01.005](https://doi.org/10.1016/j.rse.2008.01.005)

### VIIRS Active-Fire Research

[3] Schroeder, W., Oliva, P., Giglio, L., and Csiszar, I. A. (2014). The New VIIRS 375 m Active Fire Detection Data Product: Algorithm Description and Initial Assessment. *Remote Sensing of Environment*, 143, 85–96. [https://doi.org/10.1016/j.rse.2013.12.008](https://doi.org/10.1016/j.rse.2013.12.008)

### Cross-Sensor Comparison Research

[4] Li, F., Zhang, X., Kondragunta, S., and Csiszar, I. (2018). Comparison of Fire Radiative Power Estimates From VIIRS and MODIS Observations. *Journal of Geophysical Research: Atmospheres*, 123(9), 4545–4563. [https://doi.org/10.1029/2017JD027823](https://doi.org/10.1029/2017JD027823)

[5] Vadrevu, K. and Lasko, K. (2018). Intercomparison of MODIS AQUA and VIIRS I-Band Fires and Emissions in an Agricultural Landscape—Implications for Air Pollution Research. *Remote Sensing*, 10(7), 978. [https://doi.org/10.3390/rs10070978](https://doi.org/10.3390/rs10070978)

[6] Coskuner, K. A. (2022). Assessing the Performance of MODIS and VIIRS Active Fire Products in the Monitoring of Wildfires: A Case Study in Turkey. *iForest*, 15, 85–94. [https://doi.org/10.3832/ifor3754-015](https://doi.org/10.3832/ifor3754-015)

### FRP and Observation-Operator Research

[7] Sofiev, M. and Kouznetsov, R. (2026). Observation Operator and Detection Limits for MODIS and VIIRS Fire Radiative Power Products. *Geoscientific Model Development*, 19, 10123–10142. [https://doi.org/10.5194/gmd-19-10123-2026](https://doi.org/10.5194/gmd-19-10123-2026)

[8] Wooster, M. J., Roberts, G., Perry, G. L. W., and Kaufman, Y. J. (2005). Retrieval of Biomass Combustion Rates and Totals from Fire Radiative Power Observations. *Journal of Geophysical Research: Atmospheres*, 110, D24311. [https://doi.org/10.1029/2005JD006318](https://doi.org/10.1029/2005JD006318)

### Existing Tools and Datasets

[9] NASA Fire Information for Resource Management System (FIRMS). [https://firms.modaps.eosdis.nasa.gov/](https://firms.modaps.eosdis.nasa.gov/)

[10] Finnish Meteorological Institute. FRP_OOp. [https://github.com/fmidev/FRP_OOp](https://github.com/fmidev/FRP_OOp)

[11] Franklin, M. et al. MODIS-VIIRS-fires. [https://github.com/meredithfranklin/MODIS-VIIRS-fires](https://github.com/meredithfranklin/MODIS-VIIRS-fires)

[12] JaminB. FireFinder. [https://github.com/JaminB/FireFinder](https://github.com/JaminB/FireFinder)

[13] Arifinrupom22. FireChronicle. [https://github.com/arifinrupom22/FireChronicle](https://github.com/arifinrupom22/FireChronicle)

[14] European Centre for Medium-Range Weather Forecasts. Global Fire Assimilation System. [https://www.ecmwf.int/en/forecasts/datasets/cams-global-biomass-burning-emissions-based-fire-radiative-power-gfas](https://www.ecmwf.int/en/forecasts/datasets/cams-global-biomass-burning-emissions-based-fire-radiative-power-gfas)

[15] European Space Agency. Fire Climate Change Initiative. [https://climate.esa.int/en/projects/fire/](https://climate.esa.int/en/projects/fire/)

# 5. PROBLEM FORMULATION

## Understanding the Differences Between MODIS and VIIRS Active-Fire Observations

## 5.1 Introduction

MODIS and VIIRS provide extensive satellite-based active-fire observations that support the monitoring of wildfires, agricultural burning and other forms of biomass combustion.

Although both instruments are used for active-fire monitoring, they do not observe the Earth in exactly the same way. They have different spatial resolutions, pixel footprints, spectral characteristics, viewing geometries, acquisition times and fire-detection algorithms.

These differences influence the number of detected hotspots, the geographical representation of burning activity and the Fire Radiative Power (FRP) measurements reported by each instrument.

Consequently, directly combining MODIS and VIIRS observations can produce misleading results if the differences between their observation systems are ignored.

For example, one large MODIS fire pixel may spatially overlap several smaller VIIRS fire pixels. Similarly, two satellites may observe the same geographical region at different times when the intensity and spatial extent of a fire have already changed.

A sensor may also report no fire because it did not observe the relevant area, because the observation was unusable or because the fire signal was below its detection capability.

The central problem addressed in this research is therefore:

**How can MODIS and VIIRS active-fire observations be compared and combined into a more consistent historical representation of burning activity while accounting for differences in spatial geometry, observation timing, detection capability and measurement characteristics?**

The objective is not to make the instruments produce identical observations. It is to understand their differences and account for them when constructing a common analytical representation.

---

## 5.2 Sensor Incompatibilities

### 5.2.1 Understanding Sensor Incompatibility

Sensor incompatibility refers to differences in the way two satellite instruments collect, process and represent information about the same geographical environment.

MODIS and VIIRS are designed for Earth observation, but their measurements are generated by different instruments and processing algorithms.

This means that their original records cannot automatically be treated as equivalent.

The major incompatibilities can be divided into five categories:

1. Spatial incompatibility.
2. Temporal incompatibility.
3. Spectral and instrumental incompatibility.
4. Detection-algorithm incompatibility.
5. Data and processing incompatibility.

### 5.2.2 Spatial Incompatibility

MODIS and VIIRS have different nominal active-fire pixel resolutions.

| Instrument | Active-fire product | Nominal resolution |
| --- | --- | --- |
| MODIS | MOD14 / MYD14 | 1 km |
| VIIRS | VNP14IMG / VJ114IMG / VJ214IMG | 375 m |

A nominal 1-km MODIS fire pixel covers a larger area than a nominal 375-m VIIRS fire pixel.

Consequently, one MODIS pixel may overlap several VIIRS pixels.

Consider a simplified example:

```
          ONE MODIS PIXEL
        +-------------------+
        |       |       |   |
        |  V1   |  V2   |V3 |
        |       |       |   |
        +-------------------+
        |       |       |   |
        |  V4   |  V5   |V6 |
        |       |       |   |
        +-------------------+

       MODIS: 1 larger pixel
       VIIRS: 6 smaller pixels
```

The diagram is illustrative; actual pixel shapes and sizes vary with viewing geometry.

If both instruments observe the same burning area, the VIIRS product may represent it using multiple fire-pixel detections, while MODIS may represent it using fewer detections.

Therefore:

**Different detection counts do not necessarily indicate different physical fire activity.**

In addition, the ground footprint of a pixel changes with the instrument's viewing angle. Pixels near the edge of a satellite swath can be larger and differently shaped compared with those near nadir.

This means that nominal resolution alone is insufficient for precise spatial comparison.

### 5.2.3 Temporal Incompatibility

MODIS and VIIRS satellites do not necessarily observe a location at the same time.

Even when two observations occur on the same calendar day, their actual acquisition times may differ.

This is important because fire activity is dynamic.

A fire may:

- Increase in intensity.
- Decrease in intensity.
- Expand geographically.
- Become partially obscured by smoke or clouds.
- Be extinguished.
- Produce different FRP measurements at different observation times.

For example:

| Observation | Satellite | Acquisition time | Retrieved FRP |
| --- | --- | --- | --- |
| Observation A | MODIS | 10:30 UTC | 25 MW |
| Observation B | VIIRS | 11:20 UTC | 38 MW |

The values are hypothetical.

The difference between the measurements may reflect actual changes in fire activity, differences in sensor characteristics or both.

Therefore, observations should not be compared using only their calendar dates.

Their actual UTC acquisition times must be retained.

Temporal difference can be represented as:

$\Delta t = |t_M-t_V|$

Where:

- $t_M$ represents the MODIS acquisition time.
- $t_V$ represents the VIIRS acquisition time.
- $\Delta t$ represents the absolute time difference.

A smaller time difference generally provides a more direct opportunity for comparison, but it does not guarantee that the same physical fire was observed.

### 5.2.4 Spectral and Instrumental Incompatibility

MODIS and VIIRS use different sets of spectral channels and have different instrument characteristics.

Although both use thermal infrared information for active-fire detection, their spectral response functions, spatial sampling, radiometric characteristics and observation geometry are not identical.

These differences influence the signal measured from a burning area.

For example:

- The thermal response of the instruments may differ.
- A small fire may contribute differently to a large and a small pixel.
- The background thermal signal may influence detection differently.
- A viewing-angle difference may change the observed signal.
- Atmospheric conditions may affect the radiation received by each instrument differently.

The resulting observations therefore do not represent perfectly identical measurements of the same physical phenomenon.

### 5.2.5 Detection-Algorithm Incompatibility

Both MODIS and VIIRS use contextual fire-detection approaches, but their algorithms are specifically adapted to their respective instruments.

The algorithms consider thermal signals, neighbouring pixels, background conditions and additional tests.

Their input bands, processing details and quality classifications differ.

Consequently:

- A pixel may be classified as fire by one algorithm but not the other.
- A small fire may be more easily detected by one instrument.
- The same thermal source may receive different confidence or quality classifications.
- A non-fire thermal anomaly may affect the two systems differently.

The confidence values of MODIS and VIIRS must therefore not automatically be treated as directly equivalent probabilities.

They should be preserved and interpreted using their respective product documentation.

### 5.2.6 Data and Processing Incompatibility

The products also differ in how their scientific information is organised.

For example:

- MODIS and VIIRS use different product identifiers.
- Their original file formats may differ.
- Their fire masks and quality information use product-specific definitions.
- Their collection and algorithm versions must be tracked separately.
- Their pixel-location and geometry information may be stored differently.

A common data structure is necessary, but standardization must not remove important source information.

The original values should be preserved alongside standardized fields.

### 5.2.7 Summary of Sensor Incompatibilities

| Incompatibility | Main difference | Possible consequence |
| --- | --- | --- |
| Spatial | Different pixel resolution and footprint | Different detection counts and spatial representation |
| Temporal | Different acquisition times | Changing fire conditions between observations |
| Spectral | Different spectral response characteristics | Different measured thermal signals |
| Algorithmic | Different fire-detection and classification procedures | Different detection outcomes and confidence information |
| Measurement | Different retrieval and observation characteristics | Different FRP values |
| Data structure | Different fields, formats and processing versions | Difficulties in direct data integration |

### Problem Identified

Directly combining the two datasets may introduce inconsistencies because they represent burning activity through different observation systems.

A scientifically meaningful comparison must preserve these distinctions rather than hiding them through simple data merging.

---

## 5.3 Spatial and Temporal Differences

Spatial and temporal differences are two of the most important reasons why satellite observations can disagree.

They are also the foundation of the proposed cross-sensor candidate-association method.

### 5.3.1 Spatial Resolution Differences

Spatial resolution refers to the approximate ground area represented by an individual satellite pixel.

For the selected active-fire products:

- MODIS has a nominal resolution of approximately 1 km.
- VIIRS 375-m active-fire products use higher-resolution I-band observations.

The difference means that a burning area may produce a different number of fire pixels in the two instruments.

Consider a forest fire covering an area smaller than the nominal MODIS pixel size.

MODIS may report one detected pixel.

VIIRS may report several fire pixels over the same geographical region.

This is not necessarily an inconsistency in the actual fire activity. It may be a consequence of how the instruments sample the burning area.

**Research implication:** Detection counts must be interpreted together with the spatial resolution and footprints of their corresponding observations.

### 5.3.2 Pixel Footprint Differences

A satellite pixel represents a geographical area rather than an infinitely small coordinate.

The actual ground footprint depends on:

- Spatial sampling characteristics.
- Viewing angle.
- Scan position.
- Satellite altitude.
- Instrument geometry.
- Along-track and across-track sampling.

The nominal resolution describes the product's characteristic spatial sampling, but it does not guarantee an identical square ground footprint for every observation.

Two pixels with nearby centre coordinates may represent different ground areas.

Conversely, two pixels with centre coordinates that are relatively far apart may still have overlapping ground footprints.

This creates a limitation in matching methods that rely exclusively on centre-to-centre distance.

### 5.3.3 Why Centre-Distance Matching Is Insufficient

Consider two satellite observations:

```
       MODIS FOOTPRINT

      +-------------------+
      |                   |
      |      * M          |
      |                   |
      |     +------+      |
      |     | V    |      |
      +-----|------+------+
            |     |
            +-----+

       M = MODIS pixel centre
       V = VIIRS pixel centre
```

The smaller VIIRS footprint may be inside the larger MODIS footprint.

The centre distance alone does not describe the amount of spatial overlap.

Therefore, comparing actual footprint geometries provides additional information.

### 5.3.4 Measuring Footprint Compatibility

When suitable footprint polygons are available, spatial overlap can be evaluated using Intersection over Union.

$IoU = \frac{Area(A\cap B)}{Area(A\cup B)}$

Where:

- $A$ is the MODIS footprint.
- $B$ is the VIIRS footprint.
- $A\cap B$ represents their shared area.
- $A\cup B$ represents their combined area.

An IoU value ranges from 0 to 1.

- 0 indicates no spatial overlap.
- 1 indicates identical footprint geometry.

However, IoU alone may be insufficient when one sensor's footprint is much larger than the other's.

A second measure can be calculated:

$$
O_s = \frac{\text{Area}(A \cap B)}{\min(\text{Area}(A), \text{Area}(B))}
$$

This represents the fraction of the smaller footprint covered by the larger footprint.

For example, when a smaller VIIRS footprint is completely contained inside a larger MODIS footprint:

- IoU may be relatively small.
- Smaller-footprint overlap may equal 1.

Using both measures provides a more informative description of footprint compatibility.

### 5.3.5 Temporal Differences Between Satellite Observations

Satellite observations are snapshots of the Earth at particular acquisition times.

The same physical fire can produce different thermal measurements at different moments.

For example:

```
          FIRE ACTIVITY OVER TIME

  10:00       10:30       11:00       11:30
    |           |           |           |
    v           v           v           v

  Lower       Increasing   High        Decreasing
  activity    activity      activity    activity

    MODIS       VIIRS        ---          ---
  observes    observes
```

This is a simplified illustration of changing fire activity.

It demonstrates why comparing two measurements without considering acquisition-time differences can lead to misleading conclusions.

### 5.3.6 Temporal Compatibility

A candidate association should consider whether the two observations were acquired close enough in time to make a meaningful comparison.

The absolute time difference is:

$\Delta t = |t_M-t_V|$

The research methodology should test multiple time windows rather than assuming that one fixed interval is universally correct.

The initial experimental windows may include:

| Temporal window | Intended purpose |
| --- | --- |
| 5 minutes | Near-contemporaneous comparison |
| 15 minutes | Short time separation |
| 30 minutes | Existing baseline comparison |
| 60 minutes | Wider temporal candidate search |
| 120 minutes | Broad comparison where satellite-pair timing justifies it |

These are experimental settings, not universal definitions of the same fire event.

A larger time window may increase the number of candidate relationships, but it can also increase the possibility of associating observations from different stages of fire activity.

### 5.3.7 Combined Spatial-Temporal Compatibility

Spatial and temporal evidence should be considered together.

A spatially close observation acquired several hours later may represent a different stage of burning activity.

Similarly, observations acquired close together in time may refer to different fires if their geographical footprints are separate.

The proposed matching approach therefore considers:

1. Spatial footprint compatibility.
2. Footprint boundary separation.
3. Centre-to-centre distance.
4. Acquisition-time difference.
5. Sensor and platform information.
6. Relevant observation-quality information.

The output is a candidate relationship, not a confirmed physical fire identity.

### Problem Identified

Point-distance and fixed-time approaches cannot fully represent differences in the areas observed by the two instruments or changes in fire activity between acquisition times.

A more meaningful comparison requires actual or reconstructed pixel footprints and precise acquisition-time information.

---

## 5.4 Detection and Measurement Differences

Spatial and temporal differences explain only part of the problem.

Even when two satellites observe approximately the same location at similar times, their algorithms may produce different fire detections and measurements.

### 5.4.1 Detection Differences

A satellite active-fire detection is the output of an algorithm that classifies a pixel based on measured thermal signals and additional conditions.

It is not a direct confirmation that a physical fire exists at a particular coordinate.

MODIS and VIIRS have different spatial sampling and detection characteristics.

These differences may affect their ability to detect:

- Small fires.
- Low-intensity burning.
- Fires partially covered by clouds.
- Fires close to the edge of a swath.
- Fires with low thermal contrast against the background.

### 5.4.2 Omission Errors

An omission error occurs when a fire is present but the satellite product fails to report it.

Potential causes include:

- The fire is below the instrument's detection sensitivity.
- The fire occupies a small fraction of the pixel.
- Cloud or other atmospheric conditions obstruct the signal.
- The observation is affected by unfavourable geometry.
- The thermal signal is insufficiently different from the surrounding background.
- The location is not covered by a usable observation.

An omission error is important because the absence of a hotspot record does not establish the absence of physical burning.

### 5.4.3 Commission Errors

A commission error occurs when the algorithm reports a fire detection that is not supported by the available reference evidence.

Potential causes include:

- Sun glint.
- Reflective surfaces.
- Industrial thermal sources.
- Bright targets.
- Other unusual thermal signals.

Consequently, satellite fire records must be interpreted using their quality information and relevant environmental conditions.

### 5.4.4 Observation Opportunity and Detection Capability

It is necessary to distinguish between two related but different concepts.

**Observation opportunity:** Did the satellite cover the location under conditions suitable for interpreting the observation?

**Detection capability:** Given a usable observation, was the fire sufficiently detectable by the instrument and algorithm?

Consider a VIIRS detection for which no MODIS hotspot record exists.

Possible explanations include:

| Situation | Interpretation |
| --- | --- |
| MODIS did not cover the location | No MODIS observation opportunity |
| MODIS observed the location through cloud or unusable conditions | Inconclusive MODIS observation |
| MODIS had a usable observation but did not detect fire | Valid non-detection |
| Fire signal was below estimated MODIS sensitivity | Possible sensitivity-related omission, if supported by evidence |

These explanations must not be assigned without corresponding product and observation evidence.

### 5.4.5 Differences in Confidence and Quality

MODIS and VIIRS contain confidence and quality information.

However, their confidence systems are product-specific.

A particular confidence category in MODIS cannot automatically be interpreted as equivalent to a similarly named category in VIIRS.

The original confidence and QA values should therefore remain separate.

The comparison process should document:

- Product-specific quality rules.
- Confidence classification.
- Day/night conditions.
- Missing and invalid values.
- Cloud and other observation limitations.

### 5.4.6 Measurement Differences: Fire Radiative Power

Fire Radiative Power measures the rate at which a fire emits radiative energy.

It is expressed in megawatts (MW).

Although MODIS and VIIRS both provide FRP measurements, their retrievals are influenced by different instrument characteristics and observation conditions.

Relevant factors include:

- Pixel area.
- Spectral response.
- Viewing geometry.
- Background thermal signal.
- Day/night conditions.
- Cloud obstruction.
- Retrieval algorithms.
- Fire-size and intensity distributions.

A MODIS FRP value and a VIIRS FRP value should therefore not automatically be treated as identical measurements of the same physical fire.

### 5.4.7 Evidence From Previous Research

Li et al. (2018) found that the relationship between MODIS and VIIRS FRP changes with spatial scale.

Their analysis reported relatively comparable FRP estimates for many individual fire clusters, with notable differences for some large boreal fires. At continental and global scales, the relationship varied by season and geographical context.

This demonstrates that a relationship observed at one analytical scale cannot automatically be applied at every other scale.

Sofiev and Kouznetsov (2026) further investigated the FRP detection limits of MODIS and VIIRS and developed observation operators for pixel-level and gridded FRP products.

Their results demonstrate that detection sensitivity depends on pixel size, observation conditions and sensor characteristics. Their study also identifies substantial geographical variation in fire-detection probability.

These findings support the need to account for sensor-specific detection limitations when comparing FRP and observed burning activity.

### 5.4.8 Why Should Raw FRP Not Simply Be Combined?

Suppose a fire is observed by both sensors.

MODIS reports 30 MW, while VIIRS reports 45 MW.

Adding the values to obtain 75 MW would not necessarily represent the actual radiative power of the fire.

The two instruments may have observed the same burning activity, and their measurements may overlap in both time and space.

Likewise, averaging the values without accounting for their observation characteristics may hide meaningful differences.

Therefore, the original FRP measurements must remain separate.

Any adjusted or harmonized measurements must be generated through a documented scientific method and accompanied by relevant assumptions and uncertainty.

### 5.4.9 The Role of FRP Observation Operators

An observation operator provides a mathematical relationship between an underlying or modelled quantity and the measurement that a particular observing instrument would produce.

It can account for observational characteristics such as:

- Sensor-specific sensitivity.
- Pixel area.
- Detection limits.
- Day/night conditions.
- Observation coverage.

The work by Sofiev and Kouznetsov (2026) provides a directly relevant scientific framework for understanding and modelling MODIS and VIIRS FRP detection limitations.

However, an observation operator is not simply a universal conversion coefficient that turns every MODIS FRP value into a VIIRS FRP value.

Its use must follow the published method and the scientific question being investigated.

### Problem Identified

Differences in detection and measurement characteristics can produce apparent sensor disagreement even when the instruments observe related burning activity.

A valid comparison must account for quality, coverage, detection sensitivity and the limitations of the respective FRP retrievals.

---

## 5.5 Formal Problem Definition

The problem can be expressed as the comparison of two collections of active-fire observations.

Let:

$M={m_1,m_2,\ldots,m_n}$

represent the MODIS observation records.

Similarly:

$V={v_1,v_2,\ldots,v_k}$

represent the VIIRS observation records.

Each observation contains some or all of the following information:

$$
o_i = (\text{id},\ \text{sensor},\ \text{platform},\ t,\ p,\ G,\ \text{QA},\ \text{FRP},\ \text{BT})
$$

Where:

- (id) = observation identifier.
- (sensor) = MODIS or VIIRS.
- (platform) = satellite platform.
- (t) = acquisition time.
- (p) = representative geographic position.
- (G) = ground footprint geometry, where available.
- (QA) = product-specific quality information.
- (FRP) = Fire Radiative Power.
- (BT) = brightness temperature or associated thermal information.

Not every product contains every field in an identical format. Missing fields must be recorded as unavailable rather than silently replaced with invented values.

### 5.5.1 Problem 1 — Standardizing Different Observations

The first problem is to represent observations from both instruments in a common structure while retaining their original sensor-specific information.

The standardization process must preserve:

- Source platform.
- Product and collection.
- Acquisition time.
- Original detection coordinates.
- Original FRP and thermal measurements.
- Quality and confidence information.
- Original source identifiers.

### 5.5.2 Problem 2 — Establishing Observation Opportunity

For a geographical area and observation period, determine whether each sensor had a usable observation opportunity.

The observation state should distinguish:

1. Not covered.
2. Covered but unusable.
3. Observed without a detected fire.
4. Fire detected.

This information must be derived from product-specific swath, fire-mask, geolocation and QA information.

### 5.5.3 Problem 3 — Establishing Candidate Associations

For a MODIS observation ($m_i$) and a VIIRS observation ($v_j$), calculate:

$\Delta t_{ij}=|t_{m_i}-t_{v_j}|$

Where both footprints are available, calculate:

$$
IoU_{ij} = \frac{\text{Area}(G_{m_i} \cap G_{v_j})}{\text{Area}(G_{m_i} \cup G_{v_j})}
$$

Also calculate their representative-centre distance and, where possible, footprint boundary separation.

A pair can be retained as a candidate when it satisfies the configured temporal and spatial eligibility rules.

These rules are experimental parameters and must be evaluated rather than presented as universal scientific constants.

The association must retain all qualifying candidate relationships, including one-to-many and many-to-many cases.

### 5.5.4 Problem 4 — Establishing Measurement Comparability

Raw MODIS and VIIRS FRP observations must first be compared in their original form.

Where the published methodology and required data are available, a sensor-aware observation-operator analysis can then be investigated.

The objective is to understand whether the differences can be explained by sensor sensitivity, pixel geometry, observation conditions and detection limits.

### 5.5.5 Expected Analytical Output

The final analytical representation should retain separate information about:

| Output | Meaning |
| --- | --- |
| Native MODIS observations | Original MODIS detection records |
| Native VIIRS observations | Original VIIRS detection records |
| Observation opportunity | Evidence of sensor coverage and usability |
| Candidate associations | Possible relationships between MODIS and VIIRS observations |
| Candidate event groups | Groups of potentially related observations |
| FRP comparison | Original and scientifically adjusted measurements, where available |
| Common-grid summaries | Spatial and temporal burning-activity indicators |
| Uncertainty information | Evidence limitations and processing uncertainty |

The framework must not automatically equate a candidate association with a confirmed physical fire event.

---

## 5.6 Research Hypotheses

The scientific problem can be converted into a set of testable hypotheses.

A hypothesis is a statement that can be examined through observations, experiments and statistical analysis.

These hypotheses are proposed research statements. They are not results or conclusions.

Each hypothesis should be evaluated against a suitable baseline using the same study period, geographical area and clearly documented data-selection rules.

### Hypothesis 1 — Footprint-Aware Matching Improves Candidate-Association Quality

**H1:**

A footprint-aware spatial-temporal matching method will identify more scientifically plausible MODIS–VIIRS candidate relationships than a method based only on centre-to-centre distance and temporal thresholds.

#### Explanation

Centre-distance matching uses the positions of the detected pixels.

However, two pixels may overlap even when their centres are relatively far apart. Conversely, two centres may be close even when the represented ground areas have little overlap.

Using actual or reconstructed pixel footprints can provide more meaningful spatial evidence.

#### How to Test H1

Compare:

- Distance-only matching.
- Combined centre-distance and time matching.
- Footprint-overlap and time matching.

Use an independently reviewed reference set of candidate relationships.

Evaluate:

- Precision.
- Recall.
- F1-score.
- False candidate relationships.
- Missed plausible relationships.
- Number of ambiguous candidate groups.

**Expected direction:** At comparable recall, the footprint-aware method should provide higher precision or a better balance between precision and recall.

The result must be established through independent reference labels, not through the number of candidate pairs alone.

### Hypothesis 2 — Observation Opportunity Improves Interpretation of Sensor Disagreement

**H2:**

Including explicit observation-opportunity information will reduce the number of cases in which missing satellite detections are incorrectly interpreted as valid non-detections.

#### Explanation

A missing MODIS hotspot may occur because the sensor did not cover the region, because observation quality was insufficient or because the algorithm did not detect a fire despite a usable observation.

Without coverage information, these cases can be incorrectly treated as equivalent.

#### How to Test H2

Compare two interpretations of unmatched observations:

**Method A:** Interpret unmatched observations using only the presence or absence of hotspot records.

**Method B:** Interpret unmatched observations using the observation-opportunity layer.

Measure:

- Number of unmatched records.
- Number without sensor coverage.
- Number with unusable observations.
- Number with valid non-detections.
- Number with insufficient evidence.
- Proportion of cases whose interpretation changes after opportunity information is included.

**Expected direction:** The opportunity-aware approach should provide a more informative classification of unmatched observations and reduce unsupported non-detection conclusions.

### Hypothesis 3 — Cross-Sensor Detection Differences Depend on Observation Conditions and Spatial Scale

**H3:**

The difference between MODIS and VIIRS detection counts is influenced by spatial resolution, observation timing, viewing geometry and fire-observation conditions, rather than being represented adequately by one universal conversion factor.

#### Explanation

VIIRS 375-m observations and MODIS 1-km observations represent different spatial sampling systems.

The number of reported detections may also depend on:

- Fire size.
- Fire intensity.
- Pixel area.
- Day/night conditions.
- Cloud and observation coverage.
- Geographical region.

Previous MODIS–VIIRS comparisons have demonstrated that sensor relationships change across spatial scales and geographical conditions.

#### How to Test H3

Compare the two sensors across:

- Individual observation records.
- Candidate fire groups.
- Common spatial-grid cells.
- Daily and monthly summaries.

Stratify the analysis by:

- Day and night.
- Viewing geometry.
- Geographical region.
- Fire type or land-cover category, where supported.
- Observation opportunity.

**Expected direction:** The MODIS–VIIRS detection-count relationship will vary across relevant observation conditions and analytical scales.

This hypothesis can be tested using statistical comparisons and regression models, provided the study design has adequate observations for each category.

### Hypothesis 4 — Sensor Characteristics Influence FRP Comparability

**H4:**

The difference between original MODIS and VIIRS FRP observations varies with sensor-specific detection limits, pixel area, observation conditions and spatial scale.

#### Explanation

MODIS and VIIRS do not have identical FRP retrieval characteristics.

The relationship between their measurements may change depending on:

- Pixel size.
- Day/night conditions.
- Viewing angle.
- Detection sensitivity.
- Fire characteristics.
- Spatial aggregation.

#### How to Test H4

Compare:

1. Original MODIS FRP.
2. Original VIIRS FRP.
3. FRP observations grouped by suitable candidate relationships.
4. FRP observations aggregated onto a common analysis grid.
5. Observation-operator-based results, where the published method can be correctly implemented.

Evaluate:

- Bias.
- Mean Absolute Error.
- Root Mean Squared Error.
- Correlation.
- Differences across day/night and spatial categories.
- Differences across relevant observation conditions.

**Expected direction:** FRP differences will show systematic variation with relevant observation characteristics rather than behaving as one constant sensor offset.

Do not claim that the observation operator must reduce every sensor-to-sensor error. Its performance and applicability must be evaluated using the correct comparison design and reference information.

### Hypothesis 5 — Observation-Operator-Aware Analysis Improves Detection-Limitation Representation

**H5:**

An observation-operator-aware analysis will provide a more realistic representation of sensor-specific FRP detection limitations than an approach that assumes every valid modelled or expected FRP value is directly observable.

#### Explanation

A fire may exist physically but remain below a sensor's detection threshold.

A modelled fire signal and a satellite-retrieved FRP value therefore do not necessarily represent equivalent observational quantities.

The published work of Sofiev and Kouznetsov develops pixel-level and gridded observation operators to account for these limitations.

#### How to Test H5

Compare:

- An identity-operator baseline, which assumes the modelled and observed quantities are directly equivalent.
- The published sensor-aware observation-operator approach.

Evaluate:

- Estimated detection limits.
- Detection probabilities.
- Differences by sensor.
- Differences by pixel area.
- Differences between day and night.
- Geographical variation.
- The effects of missing and cloud-obscured observations.

**Expected direction:** The observation-operator approach should provide more explicit and differentiated estimates of detection limitations than the identity baseline.

Its value must be assessed using the assumptions, inputs and evaluation procedure defined by the published method.

### Hypothesis 6 — The Proposed Framework Produces More Informative Historical Activity Summaries

**H6:**

A historical burning-activity representation that preserves sensor-specific observations and includes observation-opportunity information will be more interpretable than a summary based only on combined hotspot counts.

#### Explanation

A simple calendar may show the number of detected hotspots per day or month.

However, that number alone does not explain:

- Which sensor contributed the detections.
- Whether the area was observed.
- Whether some observations were unusable.
- How many records are possible cross-sensor associations.
- Whether FRP measurements overlap.
- How reliable the derived activity summary is.

#### How to Test H6

Compare a hotspot-count-only calendar with a coverage-aware calendar.

Evaluate:

- Availability of source-level evidence.
- Ability to distinguish no observation from valid non-detection.
- Visibility of sensor-specific contributions.
- Traceability of summary values.
- Completeness of uncertainty and quality information.
- User ability to interpret example cases correctly.

This hypothesis requires both technical checks and, for the user-interpretability part, a structured usability evaluation.

---

## 5.7 Summary of Research Hypotheses

| ID | Research hypothesis | Main variable or outcome | Evaluation method |
| --- | --- | --- | --- |
| H1 | Footprint-aware matching improves candidate-association quality | Precision, recall and F1 | Independent reference comparison |
| H2 | Observation opportunity improves unmatched-record interpretation | Opportunity-state classifications | Classification and coverage analysis |
| H3 | Detection-count differences depend on observation conditions and spatial scale | Sensor detection-count relationship | Stratified statistical analysis |
| H4 | FRP differences depend on sensor and observation characteristics | FRP bias, MAE and RMSE | Sensor-specific comparison |
| H5 | Observation operators improve representation of detection limitations | Detection limits and detection probabilities | Operator versus identity-baseline evaluation |
| H6 | Coverage-aware summaries are more informative than combined hotspot counts | Evidence completeness and interpretability | Technical and usability evaluation |

### 5.7.1 Null and Alternative Hypotheses

For formal evaluation, each hypothesis can be represented through a null hypothesis and an alternative hypothesis.

| ID | Null hypothesis (H0) | Alternative hypothesis (H1) |
| --- | --- | --- |
| 1 | Footprint-aware matching does not improve association quality over the selected baseline | Footprint-aware matching improves association quality |
| 2 | Observation opportunity does not materially improve the classification of unmatched records | Observation opportunity improves unmatched-record interpretation |
| 3 | Detection-count differences do not vary systematically with the selected observation conditions and spatial scales | Detection-count differences vary with one or more relevant conditions or scales |
| 4 | FRP differences are not systematically associated with the selected sensor and observation characteristics | FRP differences are associated with one or more relevant characteristics |
| 5 | The observation operator does not improve the representation of detection limitations over the identity baseline | The observation operator provides a more differentiated representation of detection limitations |
| 6 | Coverage-aware summaries provide no additional interpretive information compared with hotspot-count-only summaries | Coverage-aware summaries provide additional, measurable interpretive information |

A failure to reject a null hypothesis does not prove that the two methods are identical. It means that the experiment did not provide sufficient evidence for the proposed alternative under its particular design and data conditions.

---

## 5.8 Research Variables and Evaluation Measures

To test the proposed hypotheses, it is important to identify the variables that will be measured and the parameters that can be changed.

### 5.8.1 Independent Variables

Independent variables are the factors whose values or conditions are examined during the experiments.

| Variable | Example categories |
| --- | --- |
| Sensor | MODIS / VIIRS |
| Platform | Terra / Aqua / S-NPP / NOAA-20 / NOAA-21 |
| Spatial method | Centre distance / footprint overlap |
| Temporal window | 5 / 15 / 30 / 60 / 120 minutes |
| Spatial threshold | Configurable distance or footprint separation |
| Footprint overlap | IoU and smaller-footprint overlap |
| Day/night | Day / Night |
| Observation opportunity | Covered / Unusable / Valid observation |
| Pixel area | Sensor- and scan-dependent area |
| Geographical region | Selected study areas |
| FRP treatment | Raw / observation-operator-aware |

The temporal and spatial values are experimental parameters, not scientifically universal thresholds.

### 5.8.2 Dependent Variables

Dependent variables are the outcomes measured to evaluate the methods.

| Variable | What it measures |
| --- | --- |
| Candidate count | Number of possible cross-sensor associations |
| Unmatched count | Number of observations without a retained candidate |
| Ambiguous group count | Number of groups with multiple plausible relationships |
| Precision | Proportion of reported associations supported by reference labels |
| Recall | Proportion of known plausible associations identified |
| F1-score | Balance between precision and recall |
| Footprint IoU | Spatial overlap between observation footprints |
| Time difference | Temporal separation between candidate observations |
| FRP bias | Average signed difference between selected comparable FRP observations |
| MAE | Average magnitude of FRP differences |
| RMSE | Difference metric with greater penalty for large errors |
| Observed fraction | Fraction of the study area with usable observation coverage |
| Classification completeness | Ability to assign supported observation-opportunity states |

### 5.8.3 Control Variables

Control variables are conditions that must remain consistent when comparing two methods.

Where feasible, experiments should use:

- The same input granules.
- The same study region.
- The same observation period.
- The same product collections.
- The same initial quality filters.
- The same coordinate reference system.
- The same reference labels.
- The same evaluation procedure.

If these conditions change between experiments, the resulting differences may be caused by the data selection rather than the method being tested.

---

## 5.9 Assumptions and Limitations of the Problem Formulation

The proposed research is based on several assumptions that must be documented and evaluated.

### Assumption 1 — Satellite detections represent algorithm-classified observations

A detection is considered an output of the relevant satellite product's fire-detection algorithm, not an automatically confirmed physical fire.

### Assumption 2 — Product-specific geometry is required

Actual footprint information should be used where available. Approximated geometries must be labelled and their limitations documented.

### Assumption 3 — Acquisition times must be comparable

Temporal analysis should use actual acquisition timestamps, not simply calendar dates or nominal satellite crossing times.

### Assumption 4 — Quality classifications are sensor-specific

Quality and confidence information must be interpreted according to the corresponding product documentation.

### Assumption 5 — Independent validation is imperfect

Higher-resolution satellite observations and ground-based reference information may support evaluation, but they are not automatically perfect evidence of fire presence or absence at the exact acquisition time of another instrument.

### Assumption 6 — Candidate associations are not confirmed events

The spatial-temporal method identifies possible relationships between observations. Establishing the identity and duration of a physical fire requires additional evidence and a defensible event-definition method.

### Assumption 7 — FRP comparability requires scientific justification

Any adjusted FRP values must be based on a documented scientific method and must remain distinguishable from the original measurements.

### Assumption 8 — A common grid does not eliminate sensor differences

Aggregating observations onto a common grid makes certain comparisons possible, but does not automatically make the underlying measurements equivalent.

---

## 5.10 Expected Relationship Between the Problem and the Proposed Solution

The problems identified in this chapter motivate the following methodological components.

| Identified problem | Required methodological response |
| --- | --- |
| Different data structures | Source-preserving common observation model |
| Different pixel dimensions | Pixel-footprint construction and spatial overlap analysis |
| Different observation times | Acquisition-time-aware candidate association |
| Different detection algorithms | Sensor-specific quality and confidence interpretation |
| Missing or unusable observations | Explicit observation-opportunity layer |
| Different detection sensitivities | Detection-limit and observation-operator analysis |
| Different FRP measurements | Original and adjusted FRP comparison |
| Ambiguous observation relationships | Many-to-many candidate associations and uncertainty representation |
| Misleading historical detection counts | Coverage-aware spatial and temporal aggregation |

The purpose of these components is to make the final analytical output more transparent and scientifically interpretable.

---

## 5.11 Final Problem Statement

The final research problem can be stated as follows:

**MODIS and VIIRS provide valuable but non-identical active-fire observations because of differences in their spatial resolution, pixel geometry, acquisition times, spectral characteristics, detection algorithms and measurement sensitivity. Directly combining their observations may introduce misleading differences in hotspot counts, apparent sensor agreement and FRP estimates. Furthermore, the absence of a recorded fire detection does not establish that a location was observed under suitable conditions.**

**The proposed research will investigate an observation-aware, footprint-based spatial-temporal framework that preserves the original satellite records, evaluates observation coverage, identifies explainable cross-sensor candidate relationships and supports scientifically justified FRP comparison. The resulting information will be used to construct a more interpretable historical representation of satellite-observed burning activity, with explicit uncertainty and processing provenance.**

The central objective is to improve the comparability and interpretation of the observations without treating different satellite measurements as identical or presenting candidate relationships as confirmed physical fire events.

### Guiding Research Principle

**Do not assume that two satellite observations are equivalent simply because they are geographically close. Understand the area observed, the time of observation, the detection conditions and the measurement characteristics before comparing them.**

# 6. Our Project System Architecture

## 6.1 Introduction

The proposed framework is designed to process active-fire observations from MODIS and VIIRS while preserving the original satellite data and accounting for differences between their sensors, products, spatial footprints, acquisition times, and detection algorithms.

The architecture follows a modular approach. Each component performs a clearly defined task and passes structured information to the next component. This makes the system easier to test, maintain, extend, and scientifically evaluate.

The complete processing journey is:

1. Acquire satellite data from supported sources.
2. Preserve the original files and their metadata.
3. Decode the source-specific data formats.
4. Convert decoded records into a common observation schema.
5. perform quality control without destroying source information.
6. Determine whether the area was actually observable by each satellite.
7. Identify spatially and temporally related observations.
8. Analyse and harmonize measurements using sensor-aware methods.
9. Generate comparison results, summaries, and visualizations.

### 6.1.1 Main architectural objectives

The system architecture is guided by the following objectives:

| Objective | Meaning |
| --- | --- |
| Source preservation | Original satellite files must remain unchanged and retrievable. |
| Interoperability | MODIS and VIIRS records should be represented in a common structure without losing sensor-specific information. |
| Scientific traceability | Every processed result should be traceable to its original data and processing configuration. |
| Quality awareness | Invalid, cloud-obscured, and incomplete observations must not be treated as valid non-detections. |
| Sensor awareness | Differences between MODIS and VIIRS must be considered during comparison. |
| Reproducibility | The same input data and configuration should produce the same results, subject to controlled software and algorithm versions. |
| Modularity | Each processing component should be independently testable and replaceable. |
| Extensibility | Additional sensors, products, validation sources, and analysis methods should be supportable in the future. |

## 6.2 High-Level System Architecture

The system is divided into six principal processing modules:

1. Data ingestion
2. Raw-data preservation
3. Common observation schema
4. Quality control
5. Observation opportunity
6. Matching and measurement

These modules are supported by a storage layer, a backend API, and a frontend visualization layer.

### 6.2.1 Overall architecture diagram

```
             SATELLITE DATA SOURCES
                       |
          +------------+------------+
          |                         |
        MODIS                      VIIRS
     MOD14 / MYD14         VNP14IMG / VJ114IMG /
                           VJ214IMG
          |                         |
          +------------+------------+
                       |
                       v
              1. DATA INGESTION
             Source-specific adapters
                       |
                       v
             2. RAW-DATA PRESERVATION
              Original files + metadata
                 + checksums
                       |
                       v
           3. COMMON OBSERVATION SCHEMA
             Standardized observations
                       |
                       v
                4. QUALITY CONTROL
            Validation + QA interpretation
                       |
                       v
            5. OBSERVATION OPPORTUNITY
           Coverage + valid observation state
                       |
                       v
             6. MATCHING AND MEASUREMENT
                /                 \
               v                   v
        Candidate matching    Measurement analysis
               |                   |
               +---------+---------+
                         |
                         v
                 ANALYSIS RESULTS
                         |
                         v
                 BACKEND API
                         |
                         v
                FRONTEND DASHBOARD
```

**Important:** The diagram represents the intended logical architecture. It does not imply that every module has already been implemented. The distinction between the current prototype and the proposed research-grade implementation is described in Section 6.15.

### 6.2.2 Two important processing paths

The architecture contains two related but different paths.

**Path A — Observation relationship**

This path investigates whether observations from different satellites could be associated with the same location and approximate time.

```
MODIS Observations
        |
        v
Spatial-temporal analysis
        |
        v
Candidate associations
        |
        v
Ambiguous / matched / unmatched
```

**Path B — Measurement comparability**

This path investigates whether measurements reported by different sensors can be meaningfully compared.

```
MODIS measurements       VIIRS measurements
       |                         |
       v                         v
Sensor-specific analysis and corrections
                 |
                 v
        Harmonized comparison
                 |
                 v
       Uncertainty assessment
```

The two paths must not be confused. Two observations may be spatially and temporally related while reporting different FRP values. Conversely, similar FRP values do not prove that two observations represent the same physical fire.

---

## 6.3 Module 1 — Data Ingestion

### 6.3.1 What is data ingestion?

Data ingestion is the process of importing satellite data into our system and making it available for further processing.

MODIS and VIIRS data are distributed through different products and may use different file structures, metadata conventions, and quality fields. Therefore, the system should not assume that every source can be processed using one universal file reader.

Instead, it uses **source-specific ingestion adapters**.

An adapter understands a particular product or input format and converts its contents into an internal representation.

### 6.3.2 Supported data sources

The initial system focuses on the following active-fire products:

| Sensor | Platform | Active-fire product | Native product resolution |
| --- | --- | --- | --- |
| MODIS | Terra | MOD14 | Approximately 1 km |
| MODIS | Aqua | MYD14 | Approximately 1 km |
| VIIRS | Suomi-NPP | VNP14IMG | 375 m |
| VIIRS | NOAA-20 | VJ114IMG | 375 m |
| VIIRS | NOAA-21 | VJ214IMG | 375 m |

The exact product version, collection, file structure, and available metadata must be checked for each input dataset.

The system may also accept FIRMS CSV files for quick inspection, preliminary testing, and selected workflows. However, a detection-only CSV is not equivalent to a complete satellite swath product. It may not contain the full information needed to reconstruct observation opportunities or pixel-level quality conditions.

### 6.3.3 Source-specific ingestion adapters

Instead of writing one large ingestion function, the system should separate its readers.

```
                 INGESTION MANAGER
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
      MODIS HDF      VIIRS Reader   FIRMS CSV
       Adapter        Adapter       Adapter
          |             |             |
          v             v             v
     Decoded MODIS  Decoded VIIRS  Decoded CSV
       records        records        records
          |             |             |
          +-------------+-------------+
                        |
                        v
                Internal data format
```

Each adapter should be responsible for:

- Reading the relevant input format.
- Extracting satellite and product metadata.
- Decoding the source-specific active-fire records.
- Extracting coordinates, time, confidence, FRP, and available quality fields.
- Preserving source-specific pixel identifiers and indices where available.
- Reporting parsing failures rather than silently skipping records.
- Passing successfully decoded data to the preservation and normalization layers.

For example, a MODIS adapter must understand the relevant MOD14 or MYD14 product structure, while the VIIRS adapter must understand the corresponding VIIRS active-fire product structure.

A FIRMS CSV adapter should preserve the original CSV fields and must not pretend that information absent from that CSV can be recovered through normalization.

### 6.3.4 Ingestion validation

Before a file is accepted for processing, the ingestion module should check:

| Check | Purpose |
| --- | --- |
| File existence | Confirm that the input file is accessible. |
| File format | Verify that the file can be read by the selected adapter. |
| Product identity | Confirm the expected product and sensor. |
| Collection/version | Record the correct product collection and version. |
| Metadata availability | Identify missing or incomplete metadata. |
| Record count | Report how many records were extracted. |
| Coordinate validation | Flag invalid latitude and longitude values. |
| Time validation | Check whether timestamps can be interpreted correctly. |
| Duplicate detection | Prevent accidental repeated imports of the same asset. |

### 6.3.5 Ingestion output

The ingestion process should produce three outputs:

1. A reference to the original source file.
2. An ingestion report describing the processing outcome.
3. A collection of decoded records ready for normalization.

A file should receive an ingestion status such as:

- `SUCCESS`
- `SUCCESS_WITH_WARNINGS`
- `FAILED`
- `QUARANTINED`

A failed file should not be silently treated as an empty dataset.

---

## 6.4 Module 2 — Raw-Data Preservation

### 6.4.1 Why preserve raw data?

Raw-data preservation means retaining the original satellite files exactly as they were received.

The system must not overwrite the original file after extracting fire pixels, correcting values, or transforming coordinates.

This is important because scientific processing may need to be repeated with:

- A different quality-control rule.
- A revised matching algorithm.
- An improved geolocation method.
- A different FRP harmonization method.
- A corrected product decoder.
- A new research hypothesis.

If only the final processed records are retained, it may become impossible to reproduce or independently investigate earlier results.

### 6.4.2 Raw-data preservation workflow

```
Original Satellite File
          |
          v
     File Reception
          |
          v
   Calculate SHA-256 Hash
          |
          v
  Capture Source Metadata
          |
          v
  Store Original File
          |
          v
 Create Raw Asset Record
          |
          v
 Link to Ingestion Run
```

### 6.4.3 Metadata to preserve

For every imported file, the system should record:

| Field | Description |
| --- | --- |
| `raw_asset_id` | Unique internal identifier for the file. |
| `original_filename` | Original filename supplied by the source. |
| `source` | Data provider or source system. |
| `product_id` | Product identifier, such as MOD14 or VNP14IMG. |
| `collection` | Product collection or version. |
| `platform` | Terra, Aqua, Suomi-NPP, NOAA-20, or NOAA-21. |
| `download_time` | Time at which the file was retrieved. |
| `acquisition_time` | Time associated with the satellite observation, where available. |
| `file_size` | Original file size in bytes. |
| `sha256` | Cryptographic hash of the original file. |
| `storage_location` | Location of the stored file. |
| `ingestion_status` | Result of the ingestion operation. |

### 6.4.4 Why use SHA-256?

SHA-256 generates a fixed-length hash from file contents.

Even a small change in the file will normally produce a different hash. This makes it useful for verifying file integrity and identifying identical content.

For example:

```
Original file
     |
     v
 SHA-256
     |
     v
  a4f9...e82b

Same file imported again
     |
     v
 SHA-256
     |
     v
  a4f9...e82b
```

Matching hashes indicate matching file content, although a hash alone does not prove where the file originated.

**Architectural rule:** Raw assets should be immutable. Any transformed or decoded representation must be stored separately and linked to its original asset.

---

## 6.5 Module 3 — Common Observation Schema

### 6.5.1 Why do we need a common schema?

MODIS and VIIRS have different product structures and sensor characteristics. Their original files do not necessarily represent information using the same field names, formats, or classifications.

For example:

- MODIS and VIIRS use different active-fire products.
- Their confidence fields have different meanings and representations.
- Their spatial footprints differ.
- Their product-specific quality information is not identical.
- Their FRP retrievals are sensor- and algorithm-dependent.

A common observation schema provides a shared structure so that the system can process both sensors using common software components.

However, standardization must not erase the original sensor-specific information.

### 6.5.2 Basic concept

```
       MODIS SOURCE RECORD
                |
                v
        MODIS DECODER
                |
                v
       COMMON OBSERVATION
              SCHEMA
                ^
                |
         VIIRS DECODER
                ^
                |
       VIIRS SOURCE RECORD
```

The schema acts as a common language between the different ingestion adapters and subsequent processing modules.

### 6.5.3 Proposed observation structure

Every decoded fire observation should be represented as an independent record.

A conceptual observation object could contain the following groups:

**A. Identification fields**

| Field | Description |
| --- | --- |
| `observation_id` | Unique internal observation identifier. |
| `source_record_id` | Identifier of the original source record, if available. |
| `raw_asset_id` | Reference to the original file. |
| `granule_id` | Source granule or acquisition identifier, where available. |

**B. Sensor and product fields**

| Field | Description |
| --- | --- |
| `sensor` | MODIS or VIIRS. |
| `platform` | Terra, Aqua, Suomi-NPP, NOAA-20, or NOAA-21. |
| `instrument` | Instrument name. |
| `product_id` | Original active-fire product identifier. |
| `collection` | Product collection. |
| `processing_version` | Product or decoder version. |

**C. Spatial fields**

| Field | Description |
| --- | --- |
| `latitude` | Observation location latitude. |
| `longitude` | Observation location longitude. |
| `footprint_geometry` | Pixel footprint geometry, when available or reliably derived. |
| `footprint_area` | Calculated footprint area, where geometry supports it. |
| `pixel_line` | Original pixel line index, where available. |
| `pixel_sample` | Original pixel sample index, where available. |
| `scan_position` | Scan-related information, where available. |
| `track_position` | Track-related information, where available. |

**D. Temporal fields**

| Field | Description |
| --- | --- |
| `acquisition_time` | Observation acquisition timestamp. |
| `acquisition_start` | Start of acquisition interval, if available. |
| `acquisition_end` | End of acquisition interval, if available. |
| `time_standard` | Time convention used for the stored timestamp. |

The internal system should use a consistent time standard, preferably UTC, while retaining the original source timestamp and its interpretation.

**E. Fire measurement fields**

| Field | Description |
| --- | --- |
| `fire_detected` | Whether the source algorithm classified the pixel as active fire. |
| `frp_raw` | Original FRP measurement. |
| `frp_unit` | Unit associated with FRP. |
| `brightness_temperature` | Source brightness-temperature values, where available. |
| `confidence_raw` | Original source confidence representation. |
| `confidence_scheme` | Description of the source confidence scale or categories. |

**F. Quality and provenance fields**

| Field | Description |
| --- | --- |
| `source_qa` | Original quality flags or bit fields. |
| `quality_status` | Derived quality-control result. |
| `decoder_version` | Version of the software used to decode the record. |
| `processing_run_id` | Identifier of the processing run. |
| `created_at` | Time the internal record was created. |

The actual presence of each field depends on the selected product. Fields that are not supplied or derivable should remain unavailable rather than being filled with invented values.

### 6.5.4 Preserve native and standardized values separately

This is one of the most important rules in the common schema.

Suppose one product provides a numerical confidence value and another uses categorical confidence labels.

The system should preserve both original representations. It should not automatically convert categories into arbitrary numerical values and then claim that the resulting confidence values are scientifically equivalent.

A safe conceptual representation is:

```
{
  "confidence_raw": "nominal",
  "confidence_scheme": "VIIRS_source_categories",
  "confidence_normalized": null,
  "normalization_method": null
}
```

A MODIS record could retain its original numerical confidence under the same field structure while recording its own confidence scheme.

Only when a justified and documented normalization method exists should `confidence_normalized` be populated.

The same principle applies to FRP: preserve the original measurement before any harmonization or transformation.

### 6.5.5 Observation is not the same as a physical fire event

The schema represents satellite observations, not confirmed physical fire incidents.

Consider this example:

```
              ONE PHYSICAL FIRE
                     |
             +-------+-------+
             |               |
             v               v
        MODIS detects    VIIRS detects
             |               |
             v               v
        Observation M    Observation V
             |               |
             +-------+-------+
                     |
                     v
              Candidate association
```

The system must preserve the two source observations independently, even when they are later associated with each other.

This prevents the accidental loss of sensor-specific information.

---

## 6.6 Module 4 — Quality Control

### 6.6.1 What is quality control?

Quality control (QC) checks whether the imported and decoded data is suitable for a particular processing task.

It is not simply a process of deleting records containing unusual values.

Satellite products contain quality flags and conditions that affect how an observation should be interpreted. Some records may be valid for one analysis but unsuitable for another.

For this reason, the system should retain the original record and attach quality information to it.

### 6.6.2 Main QC stages

**Stage 1 — Structural validation**

Checks whether the record contains the required fields and follows the expected schema.

Examples:

- Valid observation identifier.
- Recognizable product and sensor.
- Readable acquisition timestamp.
- Correct field types.

**Stage 2 — Geographical validation**

Checks whether spatial fields are valid.

Examples:

- Latitude lies within its permitted geographic range.
- Longitude lies within its permitted geographic range.
- Footprint geometry is valid, when supplied.
- Coordinates are not accidentally exchanged.

**Stage 3 — Temporal validation**

Checks whether the acquisition time is valid and interpretable.

Examples:

- Timestamp can be parsed.
- Time convention is known.
- Acquisition time is not accidentally interpreted as file-download time.
- Records can be ordered consistently.

**Stage 4 — Product-specific quality validation**

Interprets the original sensor and product quality fields.

Examples:

- Original QA bits and masks.
- Cloud-related information.
- Fire classification flags.
- Product-specific confidence information.
- Other quality information supplied by the product.

The system must use the relevant product documentation rather than assuming that MODIS and VIIRS quality flags have identical meanings.

**Stage 5 — Analysis suitability**

Determines whether a record is suitable for a particular analysis.

For instance, a record may be retained for provenance and inspection but excluded from a particular high-quality FRP comparison because it does not satisfy that analysis's quality requirements.

### 6.6.3 QC result categories

A conceptual quality status system is:

| Status | Meaning |
| --- | --- |
| `VALID` | The record passes the selected checks. |
| `VALID_WITH_WARNINGS` | The record is usable but has one or more warnings. |
| `INVALID` | The record fails one or more required checks. |
| `INCOMPLETE` | Required information is unavailable. |
| `QUARANTINED` | The record requires further inspection before use. |

These statuses describe processing suitability. They should not replace the original product QA flags.

### 6.6.4 Important QC principle

A record failing a quality rule must not automatically disappear.

Instead:

```
Decoded Observation
        |
        v
    Quality Control
        |
   +----+----+
   |         |
   v         v
 Valid    Problem found
   |         |
   v         v
Continue   Preserve record
processing + attach flags
             |
             v
       Exclude only from
       unsuitable analysis
```

This provides traceability and makes it possible to investigate how different quality rules influence the final result.

---

## 6.7 Module 5 — Observation Opportunity

### 6.7.1 What is observation opportunity?

Observation opportunity describes whether a satellite had a suitable opportunity to observe an area at a particular time.

This module is essential because **not detecting a fire does not necessarily mean that no fire existed**.

A satellite may fail to record a fire because:

- The area was outside its swath.
- Clouds obscured the surface.
- The observation was affected by invalid quality conditions.
- The fire was too small or weak for the product's detection capability.
- The observation was otherwise unsuitable for analysis.

Therefore, the system must distinguish between an area that was observed without an active-fire detection and an area that was not meaningfully observable.

### 6.7.2 Why is this module necessary?

Imagine that MODIS detects a fire but VIIRS does not.

There are several possible explanations:

```
MODIS detects a fire
         |
         v
VIIRS has no corresponding detection
         |
   +-----+------+----------------+
   |            |                |
   v            v                v
Clouds over   Area outside    Valid observation
the area      VIIRS swath     but no fire detected
   |            |                |
   v            v                v
Detection    No observation   Valid non-detection
obscured     opportunity
```

These situations have different scientific meanings.

Without observation-opportunity information, all three might incorrectly be counted as simple MODIS–VIIRS disagreements.

### 6.7.3 Proposed opportunity states

The framework should maintain an observation-opportunity layer separate from the fire-observation table.

A conceptual status system is:

| Opportunity state | Meaning |
| --- | --- |
| `DETECTED` | A valid observation exists and the active-fire algorithm detected a fire. |
| `VALID_NO_DETECTION` | The area was validly observed, but no active fire was classified. |
| `CLOUD_OBSCURED` | Cloud or related conditions prevented a meaningful surface observation. |
| `INVALID_QUALITY` | Data was acquired, but its quality was unsuitable for the selected analysis. |
| `NOT_COVERED` | The satellite did not cover the analysis area during the relevant time interval. |
| `UNKNOWN` | Available information is insufficient to determine the opportunity state. |

The exact opportunity classification must be based on the actual product information available. These are proposed internal categories, not a claim that every source product directly supplies all these labels.

### 6.7.4 Example of opportunity-aware interpretation

Suppose MODIS and VIIRS are being compared in a study area.

| Area | MODIS status | VIIRS status | Interpretation |
| --- | --- | --- | --- |
| A | Detected | Detected | Potential cross-sensor agreement. |
| B | Detected | Valid no-detection | Potential detection disagreement. |
| C | Detected | Cloud obscured | VIIRS observation is not directly comparable. |
| D | Detected | Not covered | No VIIRS observation opportunity. |
| E | Valid no-detection | Valid no-detection | Both sensors observed without detecting fire. |

Notice that Area B is different from Areas C and D.

Only Area B represents a valid observation with no corresponding fire detection. Areas C and D must not be interpreted as ordinary detection failures.

### 6.7.5 Data required for this module

Observation opportunity requires more than a list of detected fire points.

Depending on the product, the system may need:

- Full swath or granule information.
- Pixel-level active-fire masks.
- Pixel geolocation information.
- Cloud-related information.
- Product quality flags.
- Validity or fill-value information.
- Satellite coverage geometry.
- Acquisition time information.

**Important limitation:** A detection-only FIRMS CSV generally cannot provide a complete opportunity layer because the absence of a row does not reveal whether a pixel was validly observed, cloud-obscured, outside the swath, or simply not detected. Full product-level information is needed for a reliable assessment.

### 6.7.6 Opportunity must not be confused with fire detection

The system should store two distinct concepts:

1. **Observation opportunity:** Was the area meaningfully observable?
2. **Fire detection:** Did the active-fire algorithm classify a fire?

This separation is necessary for calculating meaningful detection rates and interpreting unmatched observations.

---

## 6.8 Module 6 — Matching and Measurement

This module contains two connected but logically separate components:

- Observation matching.
- Measurement harmonization and analysis.

The first evaluates relationships between observations. The second evaluates the comparability of their measurements.

### 6.8.1 Component A — Observation matching

#### What is observation matching?

Observation matching identifies MODIS and VIIRS observations that are spatially and temporally compatible.

The objective is to generate possible cross-sensor associations, not to immediately declare that two records represent the same physical fire.

#### Why is matching necessary?

A single fire may be observed by multiple satellite platforms, and each observation may have a different acquisition time and spatial footprint.

A simple comparison of latitude and longitude may therefore be insufficient.

#### Proposed matching workflow

```
       MODIS OBSERVATIONS
                |
                v
       Select relevant records
                |
                v
       Spatial candidate search
                |
                v
       Footprint relationship
                |
                v
       Temporal compatibility
                |
                v
       Candidate associations
                |
                v
       Ambiguity classification
                |
                v
       Matching results
```

The same process is applied to VIIRS observations, with candidate relationships generated between the two sensor datasets.

#### A. Spatial matching

Spatial matching determines whether two observations refer to overlapping or nearby areas.

The preferred approach is to use the available pixel footprint geometries rather than relying exclusively on their centre coordinates.

Potential spatial measures include:

**1. Centroid distance**

Measures the distance between the centres of two observation footprints.

It is useful as an initial screening measure, but two pixel centres being close does not necessarily mean that their footprints overlap.

**2. Intersection over Union (IoU)**

IoU measures the intersection of two geometries relative to their union:

$IoU(A,B)=\frac{Area(A\cap B)}{Area(A\cup B)}$

A higher value indicates greater relative overlap.

**3. Smaller-footprint overlap**

$O_{small}(A,B)=\frac{Area(A\cap B)}{\min(Area(A),Area(B))}$

This measure can be useful when comparing footprints with substantially different sizes.

**4. Boundary distance**

Measures the distance between the nearest boundaries of two footprints.

It can help distinguish adjacent footprints from spatially overlapping ones.

These measures provide different information. The system should retain the relevant metrics rather than compressing all spatial relationships into a single unexplained distance.

#### B. Temporal matching

Temporal matching evaluates the time difference between two observations.

$\Delta t = |t_{MODIS}-t_{VIIRS}|$

Candidate observations can be selected using an experimental temporal window.

For example:

| Temporal window | Purpose |
| --- | --- |
| 5 minutes | Very restrictive comparison. |
| 15 minutes | Short acquisition-time difference. |
| 30 minutes | Baseline experimental comparison. |
| 60 minutes | More permissive comparison. |
| 120 minutes | Wider sensitivity analysis. |

These values are proposed experimental settings, not universal scientific constants.

The suitable window depends on the study area, sensor acquisition conditions, fire behaviour, and research objective.

#### C. Candidate relationship output

Every candidate relationship should record:

| Field | Description |
| --- | --- |
| `candidate_id` | Unique candidate relationship identifier. |
| `modis_observation_id` | Related MODIS observation. |
| `viirs_observation_id` | Related VIIRS observation. |
| `time_difference` | Absolute difference between acquisition times. |
| `centroid_distance` | Distance between footprint centres. |
| `intersection_area` | Area of spatial overlap, where available. |
| `iou` | Intersection over Union, where available. |
| `smaller_footprint_overlap` | Relative overlap with the smaller footprint. |
| `matching_method` | Method used to generate the relationship. |
| `matching_configuration` | Thresholds and settings used. |
| `relationship_status` | Candidate classification. |

Possible relationship statuses include:

- `CANDIDATE`
- `STRONG_CANDIDATE`
- `AMBIGUOUS`
- `REJECTED`
- `UNMATCHED`

The exact classification rules must be documented and evaluated.

#### D. Many-to-many matching

The architecture should not force every MODIS observation to match exactly one VIIRS observation.

For example:

```
           MODIS
             M1
          /  |  \
         /   |   \
        v    v    v
       V1   V2   V3
          VIIRS
```

One MODIS observation may have several qualifying VIIRS candidates. Likewise, one VIIRS observation may be related to several MODIS candidates.

This is why the initial candidate-matching process should preserve all qualifying relationships.

A forced one-to-one assignment can remove scientifically relevant associations and hide ambiguity.

#### E. Matching limitations

A candidate match does not confirm that two observations represent the same physical fire.

The matching module must therefore distinguish:

1. Spatial-temporal candidate association.
2. Physical fire-event identification.

Physical event identification is a separate analytical task that may require additional temporal, spatial, and contextual evidence.

### 6.8.2 Component B — Measurement harmonization

#### What is measurement harmonization?

Measurement harmonization investigates how measurements from different sensors can be compared while accounting for their different observation characteristics.

In this project, FRP is an important measurement.

Fire Radiative Power (FRP) represents the rate at which radiant energy is emitted by a fire at the time of observation. It is commonly expressed in megawatts (MW).

However, MODIS and VIIRS do not have identical sensors, spatial resolutions, detection algorithms, or observation conditions.

Therefore, a MODIS FRP value should not automatically be treated as directly interchangeable with a VIIRS FRP value.

#### A. Keep original measurements

The system must first preserve the source measurements:

```
MODIS source FRP  ─────────┐
                           |
                           v
                    Measurement module
                           ^
                           |
VIIRS source FRP  ─────────┘
```

Original FRP values should remain unchanged.

Any derived or harmonized measurement must be stored separately and linked to its source observation.

#### B. Sensor-aware comparison

The measurement component should consider:

- Sensor identity and platform.
- Product and collection.
- Pixel footprint.
- Observation geometry.
- Detection limits.
- Product quality information.
- Available observation opportunity.
- The method used to transform or compare measurements.

The objective is to avoid treating differences caused by sensor characteristics as if they were necessarily differences in actual fire behaviour.

#### C. Observation operators

An observation operator can be used to represent how a sensor and its retrieval system observe or estimate a physical quantity.

The proposed research direction includes studying sensor-specific FRP observation operators, including the work of Sofiev and Kouznetsov (2026).

Such methods should not be simplified into an unexplained universal conversion coefficient between MODIS and VIIRS.

Their inputs, assumptions, detection limits, applicable product versions, and uncertainty representation must be understood before implementation.

#### D. Store harmonized measurements separately

A conceptual measurement result could contain:

| Field | Description |
| --- | --- |
| `measurement_result_id` | Unique identifier. |
| `observation_id` | Original observation used in the calculation. |
| `frp_raw` | Original FRP value. |
| `frp_adjusted` | Derived or harmonized FRP, if calculated. |
| `adjustment_method` | Method or observation operator used. |
| `method_version` | Implementation version. |
| `uncertainty` | Associated uncertainty, if available. |
| `processing_run_id` | Processing run that generated the result. |

The system should never replace the original FRP value with the adjusted value.

### 6.8.3 FRP and FRE must remain separate

FRP and Fire Radiative Energy (FRE) are related but different quantities.

- FRP describes the rate of radiative energy release at an observation time.
- FRE represents radiative energy integrated over a period.

Conceptually:

[

$FRE=\int_{t_1}^{t_2}FRP(t),dt$

]

A collection of instantaneous FRP measurements cannot automatically be treated as a complete FRE measurement. Temporal sampling, missing observations, and the integration method matter.

Therefore, the initial system should focus on well-defined observation-level FRP comparison. FRE estimation can be a separate extension when sufficient temporal information and a justified integration method are available.

---

## 6.9 How the Modules Work Together

The architecture should support a controlled processing sequence.

### 6.9.1 End-to-end processing example

Imagine that our system receives one MODIS file and one VIIRS file covering a study region.

**Step 1 — Data ingestion**

The source-specific adapters read the files and extract their available records.

**Step 2 — Raw-data preservation**

The original files are stored without modification. Their metadata and SHA-256 hashes are recorded.

**Step 3 — Common observation schema**

The extracted MODIS and VIIRS records are represented using the common observation structure while retaining their original product-specific fields.

**Step 4 — Quality control**

The system validates timestamps, coordinates, record structure, and source-specific QA information.

**Step 5 — Observation opportunity**

The system evaluates whether the study area was meaningfully observed by each satellite. It distinguishes valid non-detections from obscured areas and missing coverage.

**Step 6 — Observation matching**

The system searches for spatially and temporally compatible MODIS–VIIRS observations and records their candidate relationships.

**Step 7 — Measurement analysis**

The system compares original FRP measurements and, where supported by an implemented method, calculates separate harmonized results.

**Step 8 — Result generation**

The system stores the outputs with their source references, method versions, configurations, and uncertainty information.

```
       INPUT MODIS + VIIRS DATA
                   |
                   v
            DATA INGESTION
                   |
                   v
          RAW DATA PRESERVATION
                   |
                   v
          COMMON OBSERVATION MODEL
                   |
                   v
              QUALITY CONTROL
                   |
                   v
          OBSERVATION OPPORTUNITY
                   |
                   v
          MATCHING AND MEASUREMENT
                   |
          +--------+--------+
          |                 |
          v                 v
     Candidate           FRP and other
     associations        measurement results
          |                 |
          +--------+--------+
                   |
                   v
          STORED ANALYSIS RESULTS
                   |
                   v
             BACKEND API
                   |
                   v
           FRONTEND DASHBOARD
```

---

## 6.10 Storage and Data Management Architecture

The system should store each type of information separately while maintaining relationships between them.

This prevents a single observation table from becoming responsible for storing raw files, QA results, opportunity states, matching results, and harmonized measurements all at once.

### 6.10.1 Proposed logical data entities

| Entity | Responsibility |
| --- | --- |
| `IngestionBatch` | Describes a group of files imported together. |
| `RawAsset` | Stores metadata and a reference to an original file. |
| `Observation` | Stores a decoded MODIS or VIIRS observation. |
| `QCResult` | Stores validation results and quality flags. |
| `ObservationOpportunity` | Stores area- and time-specific opportunity information. |
| `CandidateAssociation` | Stores possible MODIS–VIIRS observation relationships. |
| `MeasurementResult` | Stores derived or harmonized measurements. |
| `ProcessingRun` | Records the configuration and software version used for a processing operation. |
| `AggregationResult` | Stores summarized results at a defined spatial or temporal scale. |

These names describe the proposed logical data model. They do not imply that every entity already exists in the current database.

### 6.10.2 Relationships between entities

```
IngestionBatch
      |
      v
   RawAsset
      |
      v
  Observation
      |
      +----------------------+
      |                      |
      v                      v
   QCResult          ProcessingRun
      |
      v
ObservationOpportunity
      |
      v
CandidateAssociation
      |
      v
MeasurementResult
      |
      v
AggregationResult
```

The diagram is conceptual: opportunity records may relate to an area and acquisition interval rather than to a single detected observation. Likewise, one observation can participate in multiple candidate associations.

### 6.10.3 Why separate entities?

Separation makes it possible to:

- Re-run matching without re-importing the original files.
- Change QC rules without losing previous results.
- Compare different matching thresholds.
- Keep original measurements separate from adjusted measurements.
- Track which processing configuration generated each result.
- Investigate why two observations were associated.
- Reproduce earlier analysis runs.

---

## 6.11 Backend and Frontend Architecture

The backend and frontend have different responsibilities.

### 6.11.1 Backend responsibilities

The backend manages scientific processing and persistent data.

Its responsibilities include:

- Receiving ingestion requests.
- Selecting the relevant source adapter.
- Storing raw-file metadata.
- Managing normalized observations.
- Executing quality-control procedures.
- Querying observation opportunities.
- Running matching and measurement modules.
- Storing processing results.
- Exposing analysis results through APIs.

The backend should be the authoritative location for scientific calculations. The frontend should not independently recalculate the core matching or harmonization results.

### 6.11.2 Frontend responsibilities

The frontend provides an interface through which users can explore data and understand analysis results.

Possible dashboard sections include:

1. Data ingestion and file status.
2. MODIS and VIIRS observation maps.
3. Observation quality information.
4. Coverage and observation-opportunity maps.
5. Candidate matching results.
6. FRP comparison charts.
7. Threshold sensitivity analysis.
8. Processing-run details and provenance.

A user should be able to understand not only the final result but also how that result was generated.

### 6.11.3 Conceptual application architecture

```
                USER
                 |
                 v
       REACT + VITE FRONTEND
                 |
                 v
             BACKEND API
                 |
       +---------+---------+
       |         |         |
       v         v         v
    Ingestion   Analysis  Query
    Services    Modules   Services
       |         |         |
       +---------+---------+
                 |
                 v
          PERSISTENCE LAYER
                 |
       +---------+---------+
       |                   |
       v                   v
   SQLite / DB       Raw File Storage
```

The database stores structured records and relationships. Original source files remain in file storage and are referenced through their recorded asset identifiers and storage locations.

---

## 6.12 Reproducibility, Traceability, and Error Handling

A scientific framework must provide enough information to reproduce its outputs.

Every major processing operation should record:

- Input file identifiers.
- Input observation identifiers.
- Software version.
- Processing method.
- Configuration parameters.
- Date and time of execution.
- Number of input and output records.
- Warnings and errors.
- Output identifiers.

For example, a matching run should record the spatial and temporal thresholds used.

```
Processing Run
      |
      +-- Input observations
      |
      +-- Matching algorithm version
      |
      +-- Spatial threshold
      |
      +-- Temporal threshold
      |
      +-- Geometry method
      |
      +-- Number of candidate pairs
      |
      +-- Number of unmatched records
      |
      +-- Output result identifiers
```

### 6.12.1 Sensitivity analysis

The system should support repeated processing with different matching parameters.

For example, it can compare:

- 0.5 km, 1 km, 2 km, and 5 km spatial thresholds.
- 5, 15, 30, and 60 minute temporal thresholds.

These are exploratory values already considered for the prototype. They should be evaluated using the study data rather than treated as universally correct thresholds.

The system should preserve each run independently so that the effects of changing parameters can be compared.

### 6.12.2 Error handling

The system should report errors at the module where they occur.

Examples:

| Module | Possible error | Recommended behaviour |
| --- | --- | --- |
| Ingestion | Unsupported file format | Reject or quarantine the file with an explanation. |
| Preservation | Hash or storage failure | Do not mark the asset as successfully preserved. |
| Schema | Missing required information | Record the issue and prevent unsuitable downstream processing. |
| QC | Invalid coordinates | Preserve the record and attach a quality flag. |
| Opportunity | Missing cloud or coverage information | Set the opportunity state to unknown where appropriate. |
| Matching | Missing footprint geometry | Use a clearly labelled fallback method only when permitted. |
| Measurement | Missing operator inputs | Do not invent a harmonized measurement. |

The system should favour explicit warnings and traceable exclusions over silent data loss.

---

## 6.13 Key Architectural Decisions

The following decisions define the scientific behaviour of the framework.

| Decision | Reason |
| --- | --- |
| Preserve original files | Supports auditing and future reprocessing. |
| Use source-specific adapters | Products have different formats and conventions. |
| Maintain a common observation schema | Allows shared processing while retaining source identity. |
| Keep raw confidence and FRP values | Prevents premature or unjustified transformations. |
| Store quality results separately | Allows quality rules to evolve without destroying the original record. |
| Maintain an observation-opportunity layer | Distinguishes valid non-detection from missing or unsuitable observation. |
| Prefer footprint-aware spatial comparison | Pixel centres alone may not adequately represent spatial relationships. |
| Use many-to-many candidate associations | Avoids losing potentially relevant relationships through forced one-to-one matching. |
| Separate matching from event identification | A candidate association is not proof of a physical fire event. |
| Separate original and harmonized measurements | Preserves the original scientific observations. |
| Record processing configurations | Makes results reproducible and sensitivity analysis possible. |

---

## 6.14 Future Extensions

The modular architecture allows additional capabilities without changing the basic processing foundation.

Possible extensions include:

**A. Additional satellite sources**

Sentinel-2, Sentinel-3, ASTER, or other suitable datasets could be incorporated as additional sources, subject to their products, temporal characteristics, spatial properties, and intended validation role.

**B. Physical fire-event inference**

A separate module could group related observations across time and space into estimated physical fire events. Such grouping would require its own methodology and validation.

**C. Independent validation**

Suitable independent reference data could help evaluate detection and measurement results. Potential sources include ground observations and appropriate satellite datasets. These references must be checked for temporal alignment, spatial resolution, cloud conditions, and their own limitations.

**D. Additional measurement products**

FRE and, with suitable assumptions and supporting information, possible biomass-combustion or emissions estimates could be considered as later research extensions.

**E. Advanced statistical and machine-learning techniques**

Machine learning may be explored when suitable reference labels and evaluation data are available. It is not a prerequisite for implementing the core ingestion, preservation, opportunity, matching, and measurement architecture.

---

## 6.15 Current Prototype vs Proposed Research-Grade Architecture

It is important to distinguish the capabilities already developed from the capabilities that remain part of the proposed architecture.

The following table reflects the project development context at the time this chapter was prepared.

| Component | Current prototype / progress | Proposed next development |
| --- | --- | --- |
| Frontend | React, Vite, and TypeScript application | Expand scientific maps, charts, and analysis views. |
| Backend | FastAPI and Pydantic | Expand module-specific services and processing APIs. |
| Persistence | SQLite-backed observation persistence | Extend the logical data model for provenance, QC, opportunity, matching, and measurement outputs. |
| VIIRS ingestion | Offline NOAA-20 VIIRS FIRMS CSV adapter | Add and validate full product-level VIIRS ingestion. |
| MODIS ingestion | Offline MODIS path and synthetic fixture; MOD14 HDF pixel extraction work has also been started | Integrate and validate complete product-level MODIS ingestion. |
| Raw-data preservation | Source and local processing workflows exist | Formalize immutable raw-file storage, asset metadata, and integrity verification across all sources. |
| Common observation schema | Common observation representation has been introduced | Expand it to preserve full source metadata, QA, and footprint information. |
| Quality control | Basic structural and data validation exists in the processing workflow | Implement product-aware QA interpretation and analysis-specific suitability rules. |
| Observation opportunity | Not yet established as a complete product-level module | Build coverage, cloud, validity, and valid-non-detection representation. |
| Matching | Haversine distance and time-based candidate matching are implemented as a baseline | Introduce footprint-based matching and evaluate multiple spatial metrics. |
| Sensitivity analysis | Exploratory spatial-temporal threshold grid exists | Add geometry-aware sensitivity experiments and reproducible reports. |
| Measurement harmonization | Research and design stage | Implement and validate sensor-aware FRP comparison or observation-operator methods. |
| Event identification | Separate from the existing candidate-matching baseline | Develop and validate an independent event-inference method. |

The current Haversine-based matching implementation is a useful baseline. It should not be described as a completed pixel-footprint matching solution.

Similarly, the presence of a common observation structure does not mean that the full observation-opportunity layer or sensor-aware measurement harmonization has already been implemented.

The distinction matters when presenting the project to reviewers: an architectural design, a working prototype, and a scientifically validated capability are three different levels of completion.

---

## 6.16 Final Architecture Summary

The proposed architecture is built around one central principle:

**Every scientific result should remain traceable to the original satellite observation, the conditions under which it was acquired, and the method used to process it.**

The six core modules work together as follows:

| Module | Main question it answers |
| --- | --- |
| Data ingestion | How do we read and import data from different satellite products? |
| Raw-data preservation | Can we return to the exact original input data? |
| Common observation schema | How can we represent different sensors in one shared structure without losing source information? |
| Quality control | Is the record suitable for the intended analysis? |
| Observation opportunity | Was the area actually observable, and was a valid non-detection possible? |
| Matching and measurement | Which observations are potentially related, and how can their measurements be compared responsibly? |

The resulting system is not simply a tool that places MODIS and VIIRS fire points on the same map. It is a traceable processing framework that attempts to separate sensor differences, observation conditions, detection outcomes, spatial relationships, and measurement differences.

That separation provides the foundation for scientifically meaningful MODIS–VIIRS harmonization.

# 7. Proposed Harmonization Methodology

## 7.1 Introduction

The central objective of the proposed methodology is to make MODIS and VIIRS active-fire observations more meaningfully comparable while accounting for differences in their spatial footprints, acquisition times, detection capabilities, and FRP retrieval characteristics.

A simple comparison of fire-pixel counts or FRP values is not sufficient. The two sensors have different spatial resolutions, viewing geometries, observation opportunities, and detection algorithms. Consequently, some apparent differences between their observations may arise from the observation systems themselves rather than from actual changes in fire activity.

The proposed methodology uses six connected stages:

1. Baseline distance/time matching.
2. Footprint-aware candidate matching.
3. Many-to-many observation association.
4. FRP observation-operator comparison.
5. Common-grid fire-activity analysis.
6. Evidence and uncertainty assessment.

The methodology is designed to preserve original observations and distinguish three different scientific questions:

- **Association:** Which MODIS and VIIRS observations may correspond to the same location and approximate time?
- **Measurement comparability:** How do differences in sensor characteristics influence the FRP values reported by each instrument?
- **Activity comparison:** How do the observations represent fire activity over a common geographical and temporal framework?

These questions are related, but they must not be treated as interchangeable.

### 7.1.1 Fundamental principles

| Principle | Methodological implication |
| --- | --- |
| Preserve source measurements | Never replace original FRP or confidence values with adjusted values. |
| Separate observations from events | A satellite detection is not automatically a distinct physical fire. |
| Use observation opportunity | A missing detection must not automatically be treated as a valid non-detection. |
| Respect native spatial information | Perform the most detailed matching at the original observation-footprint level wherever possible. |
| Preserve ambiguity | Do not force every observation into a single one-to-one match. |
| Account for sensor sensitivity | Apply sensor-specific methods when comparing FRP and detection capability. |
| Compare at multiple scales | Report both native-observation results and common-grid summaries. |
| Quantify uncertainty | Every derived result should include its assumptions, parameters, and limitations. |

### 7.1.2 Overall methodological workflow

```
       MODIS OBSERVATIONS
                |
                |
       VIIRS OBSERVATIONS
                |
                v
      DATA VALIDATION AND QC
                |
                v
      BASELINE DISTANCE/TIME
             MATCHING
                |
                v
       FOOTPRINT-AWARE
          MATCHING
                |
                v
        MANY-TO-MANY
         ASSOCIATION
                |
         +------+------+
         |             |
         v             v
    FRP OBSERVATION   COMMON-GRID
       OPERATORS       ANALYSIS
         |             |
         +------+------+
                |
                v
       EVIDENCE AND UNCERTAINTY
             ASSESSMENT
                |
                v
        HARMONIZED RESULTS
```

The baseline and footprint-aware approaches should be evaluated separately. The observation-operator and common-grid analyses then address measurement comparability and regional activity, respectively.

---

## 7.2 Method 1 — Baseline Distance/Time Matching

### 7.2.1 Purpose

The baseline method identifies potentially corresponding MODIS and VIIRS detections using the geographical distance between their coordinates and the time difference between their acquisitions.

It provides a relatively simple reference method against which more advanced footprint-aware matching can be evaluated.

The method uses two basic questions:

1. Are the two observations geographically close enough?
2. Were they acquired sufficiently close in time?

If both conditions are satisfied, the pair becomes a candidate association.

### 7.2.2 Required input information

For every observation, the matching module requires:

| Field | Description |
| --- | --- |
| `observation_id` | Unique internal observation identifier. |
| `sensor` | MODIS or VIIRS. |
| `platform` | Specific satellite platform. |
| `latitude` | Observation latitude. |
| `longitude` | Observation longitude. |
| `acquisition_time` | Acquisition timestamp. |
| `quality_status` | Result of quality-control checks. |
| `frp_raw` | Original FRP value, when available. |

Observation opportunity should also be available where the product information supports it.

### 7.2.3 Spatial distance calculation

The initial spatial comparison uses the geographical distance between the centres of two observations.

Since latitude and longitude are angular coordinates, a spherical distance formula can be used.

The Haversine formula is:

$a=\sin^2\left(\frac{\Delta\phi}{2}\right)+\cos(\phi_1)\cos(\phi_2)\sin^2\left(\frac{\Delta\lambda}{2}\right)$

$c=2\operatorname{atan2}(\sqrt{a},\sqrt{1-a})$

$d=R,c$

Where:

- $\phi_1,\phi_2$ = latitudes in radians.
- $\lambda_1,\lambda_2$ = longitudes in radians.
- $\Delta\phi$ = latitude difference.
- $\Delta\lambda$ = longitude difference.
- $R$ = selected Earth-radius approximation.
- $d$ = calculated centre-to-centre distance.

For a simple implementation, (R) can be taken as approximately 6,371 km.

The coordinates must be converted into radians before applying the formula.

### 7.2.4 Temporal difference calculation

The acquisition-time difference is:

$\Delta t=|t_{MODIS}-t_{VIIRS}|$

The timestamps must use the same time convention, preferably UTC.

The system must compare acquisition times, not file-download times or processing timestamps.

### 7.2.5 Candidate-generation rule

A MODIS–VIIRS pair becomes a baseline candidate when:

$d\leq D_{max}$

and

$\Delta t\leq T_{max}$

Where:

- $D_{max}$ = maximum permitted centre distance.
- $T_{max}$ = maximum permitted time difference.

For example, the existing prototype has used the following exploratory baseline:

| Parameter | Example value |
| --- | --- |
| Maximum spatial distance | 2 km |
| Maximum temporal difference | 30 minutes |

These values are starting parameters for experimentation. They are not universal scientific constants and must not be presented as validated thresholds.

### 7.2.6 Baseline matching workflow

```
          MODIS OBSERVATION
                  |
                  v
        Select possible VIIRS
             candidates
                  |
                  v
       Calculate centre distance
                  |
                  v
       Calculate time difference
                  |
                  v
       Apply distance threshold
                  |
                  v
       Apply temporal threshold
                  |
                  v
         Candidate decision
                  |
          +-------+-------+
          |               |
          v               v
      Candidate        No candidate
```

In practice, spatial indexing can be used to avoid comparing every MODIS observation against every VIIRS observation. A coarse geographical search identifies likely neighbours, after which the exact distance and time tests are applied.

### 7.2.7 Baseline output

The matching module should save:

| Field | Description |
| --- | --- |
| `candidate_id` | Unique candidate identifier. |
| `modis_observation_id` | MODIS observation reference. |
| `viirs_observation_id` | VIIRS observation reference. |
| `distance_km` | Centre-to-centre distance. |
| `time_difference_minutes` | Acquisition-time difference. |
| `distance_threshold_km` | Threshold used. |
| `time_threshold_minutes` | Threshold used. |
| `matching_method` | Baseline distance/time. |
| `run_id` | Processing run reference. |
| `candidate_status` | Candidate or rejected. |

### 7.2.8 Limitations of baseline matching

The baseline method is useful but has important limitations.

**1. It treats observations as points.**

A MODIS fire pixel and a VIIRS fire pixel represent spatial areas, not just their centre coordinates.

**2. It does not directly account for pixel-size variation.**

Pixel footprints can change across a satellite's swath.

**3. Nearby centres do not guarantee overlapping footprints.**

Two centres may be close while their actual observation areas overlap only slightly or not at all.

**4. It does not establish physical fire identity.**

Two spatially and temporally nearby observations may still correspond to different fires.

**5. It does not account for observation opportunity.**

The absence of a candidate does not establish that the other satellite observed the same area successfully.

For these reasons, the baseline method should be retained as a benchmark rather than treated as the final harmonization method.

---

## 7.3 Method 2 — Footprint-Aware Candidate Matching

### 7.3.1 Why footprint-aware matching is necessary

A satellite fire observation represents a pixel with a finite spatial footprint.

For example, the nominal nadir resolution of a VIIRS 375 m active-fire product differs from the approximately 1 km MODIS active-fire product. Actual ground footprints also vary with viewing geometry.

As a result, comparing only pixel-centre coordinates can misrepresent the geographical relationship between observations.

The footprint-aware method improves the spatial comparison by considering the actual or reliably reconstructed geographical area represented by each observation.

### 7.3.2 What is a pixel footprint?

A pixel footprint is the geographical area on Earth's surface represented by a satellite pixel.

Conceptually:

```
       MODIS FOOTPRINT
     +-------------------+
     |                   |
     |       MODIS       |
     |     observation   |
     |                   |
     +-------------------+

             +--------+
             | VIIRS  |
             |        |
             +--------+
          VIIRS FOOTPRINT
```

The footprint does not necessarily form a perfect square.

Its shape and dimensions depend on factors including:

- Instrument viewing geometry.
- Scan position.
- Satellite movement.
- Pixel aggregation.
- Ground sampling characteristics.

Therefore, the system should use source geolocation information whenever it is available.

### 7.3.3 Obtaining footprint geometry

The preferred approach is:

1. Read the original satellite granule.
2. Identify the detected fire pixel.
3. Identify the corresponding pixel position in the swath.
4. Retrieve the relevant geolocation information.
5. Obtain pixel corner coordinates or another defensible representation of its boundaries.
6. Construct a polygon representing the ground footprint.
7. Validate the resulting geometry.

The system must not automatically create an arbitrary square around a fire-pixel centre and claim that it represents the actual satellite footprint.

If reliable boundary coordinates are unavailable, the record should be marked as having incomplete footprint information. A centre-based fallback may still be used, but it must be labelled as a fallback method.

### 7.3.4 Geometric matching metrics

The footprint-aware approach evaluates several complementary spatial relationships.

#### A. Centroid distance

The distance between the geometric centres of two footprints:

$d_c=d(C_A,C_B)$

This remains useful as a screening measure.

However, centroid distance alone is not sufficient to identify footprint overlap.

#### B. Intersection area

The geographical area shared by both pixel footprints:

$I=Area(A\cap B)$

Where:

- (A) = MODIS footprint.
- (B) = VIIRS footprint.
- $A\cap B$ = common geographical area.

If (I=0), the footprints do not overlap.

#### C. Intersection over Union (IoU)

IoU measures the intersection area relative to the combined footprint area:

$IoU(A,B)=\frac{Area(A\cap B)}{Area(A\cup B)}$

A larger IoU indicates greater relative overlap.

#### D. Smaller-footprint overlap ratio

Since MODIS and VIIRS footprints may differ significantly in size, another useful measure is the fraction of the smaller footprint covered by the intersection.

$O_{small}(A,B)=\frac{Area(A\cap B)}{\min(Area(A),Area(B))}$

This can help identify a small VIIRS footprint that lies largely within a larger MODIS footprint.

For example, suppose:

- MODIS footprint area = 1.0 km².
- VIIRS footprint area = 0.14 km².
- Intersection area = 0.12 km².

Then:

$IoU=\frac{0.12}{1.0+0.14-0.12}$

$IoU\approx0.118$

But:

$O_{small}=\frac{0.12}{0.14}$

$O_{small}\approx0.857$

This illustrates why IoU and smaller-footprint overlap provide different information.

The footprints share only a relatively small fraction of their combined area, but approximately 85.7% of the smaller footprint is inside the intersection.

#### E. Boundary distance

The distance between the nearest boundaries of two footprints can help identify adjacent or nearly adjacent observation areas.

It is useful when footprints do not overlap but are spatially close.

All geometric calculations should use an appropriate projected coordinate reference system or geodesic area/distance calculations. Direct area calculations on unprojected longitude–latitude coordinates can produce misleading results.

### 7.3.5 Temporal compatibility

Spatial overlap alone does not establish that two observations are comparable.

The time difference is still calculated:

$\Delta t=|t_{MODIS}-t_{VIIRS}|$

A candidate relationship must satisfy the selected temporal compatibility rule.

The same experimental temporal windows used in the baseline stage can be retained for a fair comparison.

### 7.3.6 Proposed footprint-aware workflow

```
       MODIS FIRE PIXELS
               |
               v
       Retrieve MODIS
       footprint geometry
               |
               +------------------+
                                  |
                                  v
                           Spatial index
                                  ^
                                  |
               +------------------+
               |
       VIIRS FIRE PIXELS
               |
               v
       Retrieve VIIRS
       footprint geometry
               |
               v
        Generate possible
       spatial candidates
               |
               v
        Calculate overlap
        and boundary metrics
               |
               v
        Calculate time difference
               |
               v
        Apply documented
        candidate criteria
               |
               v
        FOOTPRINT-AWARE
         RELATIONSHIPS
```

### 7.3.7 Candidate decision strategy

A candidate should be assessed using multiple pieces of evidence:

- Footprint intersection.
- IoU.
- Smaller-footprint overlap.
- Boundary distance.
- Centroid distance.
- Acquisition-time difference.
- Geolocation quality.

A candidate may be rejected when the spatial relationship is clearly incompatible or the time difference exceeds the specified limit.

However, the methodology should not impose a universal IoU threshold without testing it against the study data.

A practical implementation can use configurable decision rules:

| Condition | Interpretation |
| --- | --- |
| Strong footprint overlap and compatible time | Strong spatial-temporal candidate. |
| Partial footprint overlap and compatible time | Candidate requiring further analysis. |
| No overlap but small boundary distance | Possible nearby relationship; retain only under a documented rule. |
| Spatially distant footprints | Reject as a candidate. |
| Excessive time difference | Reject as a candidate under the selected experiment. |
| Missing footprint geometry | Use a labelled fallback or leave the spatial relationship unresolved. |

A high-overlap candidate is not automatically a confirmed physical fire.

### 7.3.8 Geometry-related technical considerations

The implementation must account for:

**Swath-edge distortion:** Pixel size can increase away from nadir. Actual pixel dimensions should be used wherever available.

**Scan and track directions:** Footprints can be elongated or distorted differently along the two directions.

**Bow-tie effects and overlapping scans:** Redundant observations from neighbouring scans or granules should be handled consistently to avoid accidental duplication.

**VIIRS pixel aggregation:** The instrument uses different aggregation configurations across scan angles. The footprint should reflect the actual product pixel geometry.

**Coordinate-system effects:** Geometric operations should not be performed directly on longitude–latitude degrees as though they were planar metres.

**Invalid geometries:** Polygons should be checked, and any geometry repair should be recorded.

**Fallback geometry:** Centre-distance matching should remain separately identifiable from genuine footprint matching.

### 7.3.9 Expected improvement over the baseline

The main expected improvement is a more realistic representation of spatial relationships.

The method should be evaluated rather than assumed to be superior in every situation.

For example, a footprint-aware method may reduce false associations caused by close pixel centres whose actual footprints do not overlap. It may also identify useful associations between observations whose centres are relatively far apart but whose footprints overlap.

The size of these improvements must be measured using experimental results.

---

## 7.4 Method 3 — Many-to-Many Association

### 7.4.1 Why one-to-one matching is insufficient

A simple matching system may attempt to assign each MODIS observation to exactly one VIIRS observation.

However, this assumption is not always appropriate.

A single MODIS footprint may overlap several VIIRS footprints. Likewise, one VIIRS footprint may overlap several MODIS footprints.

This can occur because the sensors have different spatial resolutions and pixel geometries.

Therefore, the proposed methodology retains all qualifying candidate relationships.

### 7.4.2 Many-to-many relationship concept

Consider the following example:

```
             MODIS                 VIIRS

               M1 ---------------- V1
                \                  /
                 \                /
                  \              /
                   ---------- V2

               M2 ---------------- V3
                \                /
                 \              /
                  \------------ V2
```

In this example:

- M1 is related to V1 and V2.
- M2 is related to V2 and V3.
- V2 is related to both M1 and M2.

A system that forces V2 to match only one MODIS observation would discard a potentially useful relationship.

### 7.4.3 Bipartite graph representation

The candidate associations can be represented as a bipartite graph:

$G=(M,V,E)$

Where:

- $M$ = set of MODIS observations.
- V = set of VIIRS observations.
- E = set of qualifying cross-sensor candidate relationships.

An edge exists between two observations when they satisfy the selected spatial and temporal matching conditions.

Each edge should preserve its own evidence and matching metrics.

### 7.4.4 Association workflow

```
       MODIS OBSERVATIONS
                |
                v
        Generate all qualifying
         VIIRS candidate pairs
                |
                v
       Store candidate relationships
                |
                v
       Construct bipartite graph
                |
                v
       Identify connected components
                |
                v
        Analyse association degree
                |
        +-------+--------+
        |                |
        v                v
   Unambiguous        Ambiguous
   candidate          candidate group
        |                |
        +-------+--------+
                |
                v
          Save evidence
```

### 7.4.5 Association degree and ambiguity

The degree of an observation represents how many candidate relationships it has.

For a MODIS observation (M_i):

$deg(M_i)=\text{number of VIIRS candidates connected to }M_i$

Similarly:

$deg(V_j)=\text{number of MODIS candidates connected to }V_j$

Examples:

| Degree | Interpretation |
| --- | --- |
| 0 | No qualifying counterpart candidate. |
| 1 | One qualifying candidate. |
| Greater than 1 | Multiple qualifying candidates; relationship is potentially ambiguous. |

An observation with only one candidate is not necessarily a correct match. It merely has one candidate under the selected matching rules.

### 7.4.6 Recommended relationship statuses

| Status | Meaning |
| --- | --- |
| `UNMATCHED` | No qualifying cross-sensor candidate was found. |
| `SINGLE_CANDIDATE` | One qualifying candidate relationship exists. |
| `MULTIPLE_CANDIDATES` | More than one qualifying candidate exists. |
| `AMBIGUOUS_GROUP` | Several observations form a connected candidate group. |
| `REJECTED` | A proposed relationship failed the documented criteria. |

These labels describe relationship structure, not the certainty of physical fire identity.

### 7.4.7 Do not confuse observation matching with event identification

This distinction is essential.

**Observation matching** identifies possible relationships between satellite records.

**Physical fire-event identification** attempts to estimate whether several observations represent the same real-world fire event.

The second problem may require additional evidence such as:

- Temporal continuity.
- Spatial progression.
- Fire behaviour.
- Independent reference observations.
- Environmental context.
- Event clustering rules.

A future event-inference module could use clustering methods such as DBSCAN or HDBSCAN, but those methods must be separately designed and validated.

The many-to-many candidate graph should remain available as evidence for such a module. It should not be overwritten by a single event label.

### 7.4.8 Why preserve every qualifying relationship?

Retaining the candidate graph makes it possible to:

- Investigate ambiguous observations.
- Compare different matching thresholds.
- Evaluate the effect of geometry.
- Examine one-to-many and many-to-one relationships.
- Develop a separate event-inference method.
- Avoid losing potentially valid associations through forced assignments.

---

## 7.5 Method 4 — FRP Observation-Operator Comparison

### 7.5.1 Why is FRP comparison necessary?

Fire Radiative Power is an important measurement in active-fire products.

It represents the rate of radiative energy release from an active fire at the time of observation and is generally reported in megawatts (MW).

However, the FRP values obtained from MODIS and VIIRS are not automatically interchangeable.

The sensors have different:

- Pixel sizes and footprints.
- Spatial sampling characteristics.
- Viewing geometries.
- Detection limits.
- Retrieval algorithms.
- Acquisition times.
- Observation conditions.

A difference between their FRP measurements may therefore reflect a combination of real fire behaviour and sensor-related effects.

Li et al. (2018), for example, found that the relationship between MODIS and VIIRS FRP varied with viewing angle, season, geographical scale, and fire-cluster characteristics [2].

### 7.5.2 What is an observation operator?

An observation operator is a mathematical procedure that represents how a measurement system transforms an underlying physical quantity into the quantity that the instrument or retrieval product is expected to report.

For this project, the important idea is:

```
       Underlying fire activity
                 |
                 v
        Sensor characteristics
                 |
                 v
       Detection and retrieval
                 |
                 v
       Reported satellite FRP
```

MODIS and VIIRS do not necessarily observe and report the same underlying fire activity in exactly the same way.

An observation operator attempts to represent these sensor-specific effects.

### 7.5.3 Research foundation: Sofiev and Kouznetsov (2026)

A particularly relevant recent study is:

**Sofiev, M. and Kouznetsov, R. (2026). Observation operator and detection limits for MODIS and VIIRS Fire Radiative Power products. Geoscientific Model Development, 19, 10123–10142.**

DOI: [https://doi.org/10.5194/gmd-19-10123-2026](https://doi.org/10.5194/gmd-19-10123-2026)

The paper develops:

1. A pixel-level observation operator.
2. A grid-cell-level observation operator.
3. FRP detection-limit relationships.
4. Methods for accounting for cloud-related missing observations.
5. A symmetric approach for comparing MODIS and VIIRS FRP retrievals.

The work is particularly relevant because it treats the detection sensitivity of the sensors as part of the comparison rather than assuming that both instruments observe every fire equally well [1].

### 7.5.4 A. Pixel-level observation operator

The pixel-level method relates the detection limit to the area of the observation pixel.

The paper defines the pixel-level detection limit as:

$D_p=\lambda_{LST}A_p+\mu_{LST}$

Where:

- $D_p$ = FRP detection-limit parameter for the pixel.
- $A_p$ = pixel area.
- $\lambda_{LST}$  = coefficient associated with the relevant sensor and day/night conditions.
- $\mu_{LST}$ = corresponding intercept.

For a pixel classified as missing, the detection-limit representation is treated as effectively infinite.

The coefficients are different for MODIS and VIIRS and depend on the relevant observation conditions.

The paper also represents the transition in detection response using a sigmoid relationship. One parameter controlling the sigmoid slope is:

$r_p=r_0+\frac{r_1}{A_p-A_0}$

The coefficients are supplied by the study for its supported products and configurations.

The resulting pixel-level observation operator can be represented as:

$P_{obs}=\Xi_{pix}(P_{mdl})$

A simplified way to understand this is:

- $P_{mdl}$ represents an underlying or model-predicted FRP.
- $\Xi_{pix}$ represents the sensor-specific observation response.
- $P_{obs}$ represents the FRP expected to be reported after accounting for the operator.

The full formulation uses the detection limit and sigmoid response parameters. The exact published equations and coefficients should be used when implementing the method rather than replacing them with a guessed threshold.

### 7.5.5 Why the pixel-level operator matters

Imagine that a fire has the same underlying intensity in two locations.

One location is observed by a small, near-nadir pixel, while another is observed by a much larger pixel near the edge of a satellite swath.

The two observations may have different detection capabilities.

The operator accounts for the fact that a larger pixel generally has a different FRP detection limit.

The paper also reports different day and night detection behaviour.

For the smallest-size pixels near the middle of the swath, its reported FRP detection-limit estimates are:

| Product | Day | Night |
| --- | --- | --- |
| MODIS Collection 6.1 | 5.7 MW | 3.7 MW |
| VIIRS Collection 2 | 3.7 MW | 0.7 MW |

These values are results reported by the paper for its specified conditions. They are not universal thresholds for every pixel, scan position, region, or acquisition.

The detection limit changes with pixel size and observation conditions [1].

### 7.5.6 B. Grid-cell-level observation operator

The grid-cell operator is designed for analyses that use regular geographical grids.

It accounts for additional information that cannot be represented adequately using only an individual pixel's area.

Two important factors are:

**1. Contribution of the strongest fire pixel**

A grid cell may contain multiple detected fire pixels. The strongest pixel may contribute a substantial fraction of the total FRP.

The relationship between the strongest pixel and total grid-cell FRP affects the probability that the grid-cell activity is detected.

**2. Fraction of the grid cell successfully observed**

The fraction of validly retrieved area is represented conceptually as:

$\beta_{ret}=\frac{\text{Area represented by valid retrievals}}{\text{Total relevant grid-cell area}}$

The exact implementation must use the source product's valid, missing, cloud, and other relevant pixel states.

A grid cell with extensive cloud obscuration should not be treated like a fully observed grid cell.

The paper combines pixel-level detection information, the strongest-pixel contribution, and valid observed-area information to derive a grid-cell detection limit and observation operator.

### 7.5.7 C. Symmetric cross-sensor FRP comparison

A particularly useful part of the published methodology is its symmetric comparison approach.

Instead of comparing the original MODIS and VIIRS FRP values directly, each dataset is projected through the other sensor's observation operator.

Conceptually:

$\Xi_{MODIS}(P_{VIIRS})$

$\Xi_{VIIRS}(P_{MODIS})$

The resulting datasets are compared in the sensor-specific observational spaces.

The procedure can be illustrated as:

```
          ORIGINAL MODIS FRP
                  |
                  v
          VIIRS OBSERVATION
             OPERATOR
                  |
                  v
         MODIS expressed in
          VIIRS observation
                space

          ORIGINAL VIIRS FRP
                  |
                  v
          MODIS OBSERVATION
             OPERATOR
                  |
                  v
         VIIRS expressed in
          MODIS observation
                space

                  |
                  v
       COMPARE THE TWO RESULTS
```

The published paper uses overlapping granules, identifies the pixel observations and missing-area information, and applies the two operators in opposite directions.

This provides a more sensor-aware comparison than applying a single global FRP multiplier.

### 7.5.8 Important: observation operators are not simple conversion factors

The operator should not be interpreted as:

$FRP_{MODIS}=k\times FRP_{VIIRS}$

for one universal constant (k).

The observation response depends on conditions including:

- Sensor and product.
- Pixel area.
- Day or night observation.
- Valid or missing pixel state.
- Grid-cell resolution.
- Cloud obscuration.

Therefore, the operator must be implemented using its documented equations, coefficients, input requirements, and applicable product versions.

Also, applying an operator does not automatically reconstruct a fire that was never observed. It represents the expected measurement response under the operator's assumptions.

### 7.5.9 D. Acquisition-time differences

A further complication is that MODIS and VIIRS may observe a geographical region at different times.

Even when their footprints overlap, a fire may change intensity between the two observations.

The difference is especially important for rapidly changing fires.

Therefore, the methodology must record:

- Actual acquisition time.
- Local solar time.
- Time difference between observations.
- Day/night classification.
- Available evidence of cloud and atmospheric conditions.

The observation operator addresses sensor detection and retrieval effects; it does not, by itself, prove that the fire's physical intensity remained constant between two overpasses.

Any temporal adjustment must be documented separately.

### 7.5.10 Proposed implementation procedure

The proposed implementation should follow this sequence:

1. Preserve the original MODIS and VIIRS FRP values.
2. Identify the appropriate product collection and observation-operator coefficients.
3. Obtain the pixel footprint area and observation conditions.
4. Determine whether the observation is valid or missing.
5. Apply the corresponding pixel-level operator.
6. Determine common-grid coverage and valid observation fractions.
7. Apply the grid-cell operator when performing aggregated analysis.
8. Where appropriate, implement the symmetric cross-sensor comparison.
9. Compare the original and operator-processed results.
10. Store each derived result with its method version and input parameters.

### 7.5.11 Implementation and reproducibility

The published code and coefficient data are available through:

- FRP_OOp GitHub repository: [https://github.com/fmidev/FRP_OOp](https://github.com/fmidev/FRP_OOp)
- Zenodo archive: [https://doi.org/10.5281/ZENODO.18339604](https://doi.org/10.5281/ZENODO.18339604)

The implementation should first reproduce the paper's documented example or a small controlled test before being integrated into the full project.

The exact supported products and coefficient applicability must be checked before applying the method to MOD14, MYD14, VNP14IMG, VJ114IMG, or VJ214IMG.

Do not assume that coefficients validated for one instrument, collection, or platform automatically apply to every other product.

---

## 7.6 Method 5 — Common-Grid Fire-Activity Analysis

### 7.6.1 Why is a common grid necessary?

MODIS and VIIRS have different native spatial resolutions and pixel geometries.

A common-grid approach provides a shared geographical framework for comparing their regional fire activity.

The goal is to represent both datasets over the same geographical cells and comparable time intervals.

However, common-grid aggregation should not replace native observation-level analysis.

The recommended order is:

1. Preserve native satellite observations.
2. Perform the observation-level matching.
3. Apply appropriate quality and observation-opportunity rules.
4. Aggregate the resulting records onto a common grid.
5. Compare regional and temporal activity.

This avoids losing useful spatial information before matching is performed.

### 7.6.2 Selecting a grid resolution

The grid resolution determines the size of each geographical cell.

Possible experimental resolutions include:

| Grid resolution | General purpose |
| --- | --- |
| 0.5 km | Fine-scale exploratory analysis, where supported by the data. |
| 1 km | Initial regional comparison scale. |
| 2 km | Moderate spatial aggregation. |
| 5 km | Broader regional activity analysis. |

These are possible experiment settings, not scientifically universal choices.

A 1 km grid is a reasonable starting experiment because it is comparable to the approximate nadir resolution of MODIS. However, it does not mean that VIIRS has been reduced to MODIS's native information content or that every grid cell represents an equally precise observation.

A sensitivity experiment should evaluate whether conclusions change when the grid resolution changes.

### 7.6.3 Grid alignment

Both sensors must use:

- The same geographical study area.
- The same projection.
- The same grid resolution.
- The same grid origin and cell boundaries.
- Consistent temporal grouping rules.

For area-related analysis, an appropriate equal-area projection should be selected for the study region.

This is important because a regular grid in longitude and latitude does not represent equal ground areas at every latitude.

### 7.6.4 Assigning observations to grid cells

Each observation is assigned to one or more grid cells according to its actual footprint.

Two different approaches are possible:

**Centroid assignment:** Assign the observation to the grid cell containing its centre.

This is simpler but may lose information when footprints cross cell boundaries.

**Footprint-based allocation:** Intersect the footprint geometry with grid cells and record its area contribution to each cell.

This approach is more detailed and is preferred when reliable pixel geometries are available.

For footprint-based allocation:

$w_{p,g}=\frac{Area(A_p\cap G_g)}{Area(A_p)}$

Where:

- $A_p$ = observation footprint.
- $G_g$ = grid cell.
- $w_{p,g}$ = fraction of the pixel footprint intersecting the grid cell.

The weights can be used for spatial allocation, provided that the scientific meaning of the allocated measurement is clearly defined.

A weighted spatial allocation does not automatically mean that the original FRP retrieval has been independently measured in each intersected grid cell.

### 7.6.5 Grid-cell activity measurements

For each sensor, grid cell, and observation interval, the system can calculate several distinct outputs.

**A. Fire-pixel count**

$N_g=\sum_{p\in g}I(F_p=1)$

Where (I) is an indicator function that equals 1 when the record is included as a valid fire detection.

**B. Grid-cell FRP sum**

$P_g=\sum_{p\in g}FRP_p$

This represents the sum of the included fire-pixel FRP retrievals for the selected observation interval.

It must not be confused with FRE.

Before summation, redundant records caused by overlapping scans or duplicate granules must be handled consistently. FRP measurements from different acquisition times must not simply be added as though they were simultaneous measurements.

**C. Valid observed-area fraction**

$\beta_{ret,g}=\frac{A_{valid,g}}{A_{relevant,g}}$

Where:

- $A_{valid,g}$ = area represented by validly retrieved pixels.
- $A_{relevant,g}$ = relevant grid-cell area under the defined coverage convention.

The exact convention must distinguish areas outside the swath from areas within the swath that are missing, cloud-obscured, or otherwise invalid.

**D. Fire-pixel density**

A basic density measure is:

$D_{fire,g}=\frac{N_g}{A_{valid,g}}$

This can be expressed as detections per square kilometre of validly observed area.

Its interpretation depends on the observation interval and product characteristics. It is not a direct estimate of the number of physical fires.

**E. FRP per valid observed area**

$FRP_{density,g}=\frac{P_g}{A_{valid,g}}$

This can be useful when comparing regions with different valid observed-area fractions, provided the aggregation and spatial allocation rules are documented.

The original $P_g$ should also remain available so that normalization does not hide the underlying reported FRP total.

### 7.6.6 Opportunity-aware grid comparison

A common grid should not contain only fire counts and FRP totals.

It should also preserve the observation state.

For example:

| Grid cell | MODIS | VIIRS | Interpretation |
| --- | --- | --- | --- |
| A | Fire detected | Fire detected | Potential agreement. |
| B | Fire detected | Valid no-detection | Potential detection disagreement. |
| C | Fire detected | Cloud-obscured | Not a direct valid non-detection comparison. |
| D | Fire detected | Outside swath | No VIIRS observation opportunity. |
| E | Valid no-detection | Valid no-detection | Both sensors observed without fire detection. |

This allows the system to distinguish differences in detected activity from differences in available observation coverage.

### 7.6.7 Temporal aggregation

The system can create summaries for:

- Individual satellite overpasses.
- Daily periods.
- Weekly periods.
- Monthly periods.
- Seasonal periods.
- Annual periods.

However, the aggregation must use a consistent temporal definition.

For example, a monthly comparison should not simply compare raw detection counts if one sensor had more valid observations than the other.

Instead, the system should also report:

- Number of valid observation opportunities.
- Valid observed-area fraction.
- Number of fire detections.
- FRP statistics.
- Number of cloud-obscured observations.
- Number of periods without coverage.

Where useful, observations can be grouped using local solar time as well as calendar date. This matters because fire activity and detection sensitivity can vary during the day.

### 7.6.8 Coverage-aware activity calendar

A useful output is a calendar showing both detected activity and observation opportunity.

For each grid cell and date, it can display:

| Field | Meaning |
| --- | --- |
| `observation_count` | Number of relevant observation opportunities. |
| `valid_observation_count` | Number of valid observation periods. |
| `fire_detection_count` | Number of fire detections. |
| `frp_sum` | Sum of selected FRP observations under the defined aggregation rule. |
| `valid_area_fraction` | Fraction of relevant area observed validly. |
| `cloud_obscured_fraction` | Fraction affected by cloud or related missing conditions. |
| `activity_status` | Summary category derived from the above information. |

This is more informative than a simple calendar marking a day as active or inactive.

A day without fire detections may represent a valid non-detection, inadequate observation opportunity, or insufficient information. These cases must remain distinguishable.

### 7.6.9 Avoiding incorrect interpretation of grid results

The common grid is an aggregation tool, not a mechanism for creating new native-resolution information.

The system must not:

- Treat an interpolated value as a directly measured FRP value.
- Sum unrelated acquisition times as though they were simultaneous.
- Treat all grid cells as equally observable.
- Compare raw fire counts without considering valid observation coverage.
- Treat FRP sums as FRE.
- Interpret a grid-cell detection as proof of one physical fire event.

---

## 7.7 Method 6 — Evidence and Uncertainty Assessment

### 7.7.1 Why uncertainty matters

The proposed methodology includes multiple processing stages, and every stage introduces assumptions or potential errors.

A candidate match may be affected by geolocation uncertainty. An FRP comparison may be affected by detection sensitivity. A common-grid analysis may be influenced by the grid resolution and observation coverage.

Therefore, the system must not present a single comparison value without retaining the evidence and uncertainty associated with its calculation.

### 7.7.2 Main sources of uncertainty

| Uncertainty source | Explanation | Example |
| --- | --- | --- |
| Geolocation | Satellite coordinates and footprint boundaries are not perfectly exact. | Pixel-centre or corner-coordinate uncertainty. |
| Spatial representation | Footprint geometry may be incomplete or approximated. | Using a point-centre fallback instead of a polygon. |
| Temporal | Acquisition times differ and fire activity can change. | MODIS and VIIRS observe a fire at different stages. |
| Detection | Small or low-intensity fires may not be detected. | FRP below the effective detection limit. |
| Cloud and atmospheric effects | Clouds, smoke, and atmospheric conditions affect visibility and retrievals. | Cloud-obscured pixels. |
| Product quality | QA flags and retrieval conditions influence suitability. | Invalid or incomplete retrieval. |
| Matching parameters | Results depend on selected spatial and temporal thresholds. | 1 km versus 2 km distance threshold. |
| Measurement | Different sensor algorithms produce different FRP estimates. | Sensor-dependent FRP response. |
| Grid resolution | Aggregation changes the spatial distribution of activity. | 1 km versus 5 km cells. |
| Reference data | Independent validation data may contain its own errors or limitations. | Different acquisition time or cloud conditions. |

These sources should be assessed separately where possible rather than combined into one unexplained uncertainty score.

### 7.7.3 Evidence categories

Every important output should identify the type of evidence supporting it.

A proposed evidence classification is:

| Category | Meaning |
| --- | --- |
| `DIRECT_SOURCE_OBSERVATION` | Information reported by the original satellite product. |
| `SOURCE_QA_SUPPORTED` | Interpretation supported by product-specific quality information. |
| `GEOMETRY_DERIVED` | Result derived from pixel footprint or geolocation calculations. |
| `CANDIDATE_ASSOCIATION` | Possible cross-sensor relationship based on spatial and temporal evidence. |
| `MODEL_ADJUSTED` | Result derived using an observation operator or another documented model. |
| `INDEPENDENTLY_VALIDATED` | Result evaluated using suitable independent reference evidence. |
| `UNKNOWN_OR_INSUFFICIENT` | Available information does not support a reliable conclusion. |

These categories should not be interpreted as a simple ranking of certainty.

For example, a model-adjusted measurement is not automatically more accurate than a source observation. It is a derived estimate whose assumptions must be evaluated.

### 7.7.4 Matching uncertainty

The confidence of a candidate association depends on the available matching evidence.

Possible evidence fields include:

- Centroid distance.
- Footprint intersection.
- IoU.
- Smaller-footprint overlap.
- Boundary distance.
- Acquisition-time difference.
- Quality of geolocation information.
- Observation opportunity.
- Number of competing candidate relationships.

The system should retain the individual measures.

A single matching score may be developed for ranking candidates, but its mathematical definition and validation must be documented. It should not be labelled as the probability that two observations represent the same physical fire unless that probability has been calibrated and tested against suitable reference data.

### 7.7.5 FRP uncertainty

The FRP comparison should retain:

- Original FRP values.
- Product and collection.
- Pixel area.
- Scan or viewing information.
- Observation time.
- Quality flags.
- Applied observation operator.
- Operator coefficient version.
- Derived FRP result.
- Any available uncertainty information.

Where an observation operator is based on empirically fitted relationships, uncertainty in the fitted parameters and applicability to the selected products should also be considered.

Cloud and smoke effects must not be treated as perfectly known corrections. The published observation-operator study itself discusses limitations arising from thin clouds and smoke obscuration [1].

### 7.7.6 Sensitivity analysis

Sensitivity analysis evaluates how the final results change when important processing parameters are varied.

For matching, the existing prototype sensitivity grid provides a useful starting point:

| Spatial threshold | Temporal threshold |
| --- | --- |
| 0.5 km | 5 minutes |
| 1 km | 15 minutes |
| 2 km | 30 minutes |
| 5 km | 60 minutes |

The implementation should test combinations rather than treating the values in each row as fixed pairs.

Additional experiments can vary:

- Minimum footprint overlap.
- IoU thresholds.
- Boundary-distance thresholds.
- Day and night grouping.
- Valid-area requirements.
- Common-grid resolution.
- Opportunity classification rules.

For every configuration, report:

- Number of candidate associations.
- Number of unmatched observations.
- Number of ambiguous groups.
- Distribution of spatial distances.
- Distribution of time differences.
- FRP comparison statistics.
- Valid observed-area fraction.

If small changes in a threshold create large changes in the outcome, the result should be reported as sensitive to that parameter.

### 7.7.7 Statistical comparison metrics

When suitable reference information or paired observations are available, the methodology can use several statistical measures.

**A. Mean bias**

$Bias=\frac{1}{n}\sum_{i=1}^{n}(V_i-M_i)$

Where:

- $V_i$ = VIIRS value.
- $M_i$ = MODIS value.
- $n$ = number of valid comparison pairs or comparable units.

Positive bias indicates that VIIRS values are larger on average under the selected comparison definition.

**B. Mean absolute error**

$MAE=\frac{1}{n}\sum_{i=1}^{n}|V_i-M_i|$

**C. Root mean square error**

$RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(V_i-M_i)^2}$

**D. Relative difference**

One possible symmetric relative-difference measure is:

$RD_i=\frac{2(V_i-M_i)}{|V_i|+|M_i|}\times100$

This metric is undefined when both values are zero and can become unstable when both measurements are very small. Such cases should be handled explicitly.

Correlation can also be reported, but a high correlation does not prove that two sensors agree numerically. Bias and error measures should therefore be reported alongside correlation.

The comparison unit must be stated clearly: individual candidate pair, fire cluster, granule, grid cell, or time period.

### 7.7.8 Independent validation

Independent reference observations can help assess the reliability of detection and association results.

Potential reference sources include:

- Landsat 8 and Landsat 9.
- Sentinel-2.
- ASTER.
- Suitable ground-based fire records.
- Other independently documented active-fire information.

However, these sources are not automatically perfect ground truth.

Before using them, the system should examine:

- Acquisition-time difference.
- Spatial resolution.
- Cloud and smoke conditions.
- Geolocation accuracy.
- Whether the reference measures active fire, burned area, thermal anomalies, or another quantity.
- Whether the reference covers the same event and geographical area.

For example, a burned-area product cannot be treated as a direct observation of the exact active-fire FRP at an earlier satellite overpass.

### 7.7.9 Bootstrap and sample uncertainty

Where statistical confidence intervals are required, bootstrap resampling can be considered.

However, satellite observations are not necessarily independent.

Pixels in the same granule, observations from the same fire cluster, or repeated observations of the same event may be spatially and temporally correlated.

Therefore, resampling individual pixels independently may underestimate uncertainty.

A more suitable approach may be to resample at the level of independent granules, fire clusters, days, or geographical blocks, depending on the research question.

The selected resampling unit must be justified and documented.

### 7.7.10 Evidence record

Every derived result should include a provenance and evidence record.

| Field | Description |
| --- | --- |
| `result_id` | Unique result identifier. |
| `source_observation_ids` | Original observations used. |
| `raw_asset_ids` | References to original source files. |
| `processing_run_id` | Run that generated the result. |
| `method_name` | Method applied. |
| `method_version` | Version of the method. |
| `configuration` | Thresholds and settings. |
| `evidence_category` | Type of evidence supporting the result. |
| `uncertainty_information` | Available error or uncertainty description. |
| `validation_reference` | Independent reference, if used. |
| `limitations` | Known limitations or warnings. |

This makes the methodology auditable and allows another researcher to understand how a result was produced.

---

## 7.8 Complete Proposed Processing Algorithm

The following sequence combines the six methodological stages into one reproducible workflow.

### Step 1 — Prepare the observations

- Load the decoded MODIS and VIIRS observations.
- Confirm product identity and collection.
- Validate coordinates and acquisition times.
- Preserve original measurements.
- Apply documented quality-control rules.

### Step 2 — Establish observation opportunity

- Determine relevant satellite coverage.
- Read cloud, missing, and validity information where available.
- Identify valid non-detections.
- Distinguish cloud-obscured and uncovered areas.
- Mark unknown opportunity where the source information is insufficient.

### Step 3 — Run baseline matching

- Generate nearby MODIS–VIIRS observation candidates.
- Calculate Haversine distance.
- Calculate temporal difference.
- Apply configured distance and time thresholds.
- Store all qualifying candidate pairs.

### Step 4 — Run footprint-aware matching

- Retrieve or reconstruct valid footprint geometries.
- Build spatial indexes.
- Generate potential overlapping footprint pairs.
- Calculate intersection area and geometric metrics.
- Apply documented temporal and spatial criteria.
- Store the results separately from the baseline matches.

### Step 5 — Construct many-to-many relationships

- Preserve every qualifying candidate edge.
- Calculate observation degrees.
- Identify ambiguous groups.
- Record unmatched observations.
- Keep event identification separate.

### Step 6 — Perform FRP comparison

- Retain original FRP values.
- Select the correct sensor-specific observation-operator configuration.
- Calculate pixel-level detection-limit information.
- Apply the pixel-level operator where appropriate.
- Determine valid observed-area fractions.
- Apply the grid-cell operator for gridded analysis.
- Perform symmetric cross-sensor comparison where the required information is available.

### Step 7 — Perform common-grid analysis

- Select and document the common grid.
- Assign native observations to the grid.
- Calculate fire counts and FRP summaries.
- Calculate valid observed-area fractions.
- Separate valid non-detections from unavailable observations.
- Produce daily and longer-term activity summaries.

### Step 8 — Evaluate and validate

- Compare baseline and footprint-aware matching.
- Assess sensitivity to selected parameters.
- Evaluate FRP differences before and after operator processing.
- Compare results across grid resolutions.
- Use suitable independent reference information where available.
- Quantify and report uncertainty.

### Step 9 — Save results

- Store outputs separately from original observations.
- Record method and software versions.
- Store all processing configurations.
- Preserve warnings and exclusions.
- Generate reproducible summary reports.

### 7.8.1 End-to-end algorithm diagram

```
                  INPUT DATA
                      |
                      v
             OBSERVATION VALIDATION
                      |
                      v
             OBSERVATION OPPORTUNITY
                      |
                      v
            BASELINE DISTANCE/TIME
                   MATCHING
                      |
                      v
              FOOTPRINT-AWARE
                   MATCHING
                      |
                      v
              MANY-TO-MANY GRAPH
                      |
          +-----------+-----------+
          |                       |
          v                       v
      FRP OPERATOR            COMMON GRID
       COMPARISON              ANALYSIS
          |                       |
          +-----------+-----------+
                      |
                      v
             UNCERTAINTY ANALYSIS
                      |
                      v
             INDEPENDENT VALIDATION
                      |
                      v
             REPRODUCIBLE RESULTS
```

---

## 7.9 Proposed Experimental Plan

The methodology should be tested through independent experiments. Each experiment should answer a specific research question.

### Experiment 1 — Baseline versus footprint-aware matching

**Research question:** Does footprint-aware matching change the number and quality of MODIS–VIIRS candidate associations compared with centre-distance matching?

| Element | Description |
| --- | --- |
| Input | Same MODIS and VIIRS observation set. |
| Baseline | Haversine distance and time thresholds. |
| Proposed method | Footprint intersection, overlap metrics, and time difference. |
| Variables | Spatial threshold, time threshold, footprint criteria. |
| Outputs | Candidate counts, unmatched observations, ambiguous groups, geometric metrics. |
| Evaluation | Comparison against suitable independent reference evidence, where available. |

Expected result: A quantified assessment of how using actual footprint information changes candidate relationships.

### Experiment 2 — Effect of many-to-many association

**Research question:** How much information is lost when the system forces one-to-one matching instead of retaining all qualifying candidates?

| Element | Description |
| --- | --- |
| Input | Candidate relationships from the footprint-aware stage. |
| Baseline | One-to-one assignment for comparison purposes. |
| Proposed method | Full many-to-many candidate graph. |
| Variables | Matching configuration and graph relationships. |
| Outputs | Relationship counts, observation degrees, ambiguous groups. |
| Evaluation | Amount of candidate information retained or discarded. |

Expected result: An understanding of when one-to-many and many-to-one relationships materially affect the comparison.

The one-to-one method is a benchmark here, not the proposed scientific assumption.

### Experiment 3 — FRP observation-operator comparison

**Research question:** How does the comparison of MODIS and VIIRS FRP change after sensor-specific observation effects are represented?

| Element | Description |
| --- | --- |
| Input | Original FRP, pixel areas, product QA, and opportunity information. |
| Baseline | Direct comparison of original FRP. |
| Proposed method | Published pixel-level and, where suitable, grid-level observation operators. |
| Variables | Sensor coefficients, pixel size, observation conditions, cloud/valid-area information. |
| Outputs | Original and operator-processed FRP comparisons. |
| Evaluation | Bias, MAE, RMSE, scatter distributions, and sensitivity to acquisition-time differences. |

Expected result: A quantified evaluation of whether the published operator approach improves the comparability of the selected datasets.

The purpose is not to guarantee that the corrected values will be identical. The results must be evaluated using the assumptions and applicability limits of the method.

### Experiment 4 — Common-grid resolution and coverage analysis

**Research question:** How does the selected grid resolution affect the comparison of regional fire activity?

| Element | Description |
| --- | --- |
| Input | Quality-controlled MODIS and VIIRS observations. |
| Baseline | Native observation summaries. |
| Proposed method | Common-grid summaries at several resolutions. |
| Variables | Grid size, grid alignment, time aggregation, coverage treatment. |
| Outputs | Fire counts, FRP summaries, valid-area fractions, activity calendar. |
| Evaluation | Stability of regional patterns and sensitivity to grid choice. |

Expected result: Evidence supporting the choice of grid resolution for the intended study.

### Experiment 5 — Observation opportunity and detection disagreement

**Research question:** How does accounting for valid observation opportunity change the interpretation of unmatched detections?

| Element | Description |
| --- | --- |
| Input | Fire detections and full product-level coverage/quality information. |
| Baseline | Unmatched detection counts. |
| Proposed method | Opportunity-aware classification. |
| Variables | Valid coverage, cloud conditions, missing states. |
| Outputs | Valid non-detections, cloud-obscured cases, uncovered areas, unknown cases. |
| Evaluation | Change in the interpretation of cross-sensor disagreement. |

Expected result: A more meaningful distinction between genuine detection disagreement and absence of comparable observation opportunity.

### Experiment 6 — Evidence and uncertainty evaluation

**Research question:** How stable and reproducible are the final results under changes in method parameters and validation data?

| Element | Description |
| --- | --- |
| Input | Results from Experiments 1–5. |
| Method | Sensitivity analysis, validation, and uncertainty assessment. |
| Variables | Thresholds, geometry assumptions, grid size, observation-operator parameters. |
| Outputs | Confidence intervals where justified, parameter sensitivity, error metrics, evidence records. |
| Evaluation | Reproducibility and robustness of the conclusions. |

Expected result: A documented account of which results are robust and which depend strongly on assumptions or selected parameters.

---

## 7.10 Expected Outputs of the Methodology

The proposed methodology should produce several distinct outputs rather than one combined harmonized dataset.

| Output | Description |
| --- | --- |
| Baseline candidate table | MODIS–VIIRS candidate relationships based on distance and time. |
| Footprint-aware candidate table | Candidate relationships supported by footprint geometry. |
| Association graph | Many-to-many relationships and ambiguity information. |
| Opportunity layer | Valid coverage, valid non-detection, cloud-obscured, uncovered, and unknown states. |
| Original FRP dataset | Unmodified source FRP measurements. |
| Operator-processed FRP dataset | Derived values produced by documented sensor-specific operators. |
| Common-grid activity dataset | Spatially aggregated fire counts, FRP summaries, and coverage information. |
| Sensitivity report | Effect of changing parameters and configurations. |
| Validation report | Evaluation against suitable reference evidence. |
| Provenance report | Source data, processing versions, configurations, warnings, and derived-result lineage. |

These outputs should remain linked but logically separate.

For example, a candidate association table should not overwrite the original MODIS and VIIRS observations, and an operator-processed FRP dataset should not replace native FRP measurements.

---

## 7.11 Current Prototype and Proposed Methodology

The current implementation should be presented separately from the proposed research methodology.

| Methodological component | Existing progress | Further work required |
| --- | --- | --- |
| Baseline matching | Haversine-based distance and time candidate matching. | Formal evaluation and reproducible parameter experiments. |
| Threshold sensitivity | Exploratory spatial-temporal parameter grid. | Compare baseline and footprint-based results. |
| Observation schema | Common observation representation exists. | Expand source provenance and geometry fields. |
| Footprint-aware matching | Proposed methodology. | Retrieve pixel boundary geometry and implement polygon comparisons. |
| Many-to-many association | Existing baseline logic preserves qualifying candidate pairs. | Develop explicit relationship graph and ambiguity reporting. |
| FRP observation operators | Literature and design stage. | Implement and test the published method with applicable product coefficients. |
| Common-grid analysis | Proposed methodology. | Implement spatial allocation, grid-level summaries, and opportunity-aware metrics. |
| Evidence and uncertainty | Reproducibility and evaluation foundations exist. | Formal uncertainty budget, sensitivity reporting, and independent validation. |

The current distance-based matcher should be treated as the experimental baseline. It must not be described as a completed footprint-aware harmonization engine.

Similarly, the existence of a research design based on observation operators does not mean that FRP has already been scientifically harmonized.

---

## 7.12 Methodological Limitations and Scope

The proposed methodology has several limitations that should be stated clearly.

### A. Candidate matches do not prove physical fire identity

Spatial and temporal compatibility provides evidence of a potential association, not proof of a shared physical event.

### B. Pixel footprints may be incomplete

Some input datasets may not contain the boundary geolocation required for precise polygon construction. A fallback method must be clearly identified.

### C. Observation opportunity depends on source information

A detection-only CSV cannot reliably reconstruct all non-detection and cloud-obscuration states.

### D. FRP operators have specific applicability conditions

Published coefficients and equations must be used within their documented product and sensor scope. Extensions to unsupported products require validation.

### E. Different acquisition times can represent different fire intensities

Sensor-aware detection correction does not automatically correct changes in physical fire activity between overpasses.

### F. Common-grid aggregation can hide spatial detail

A regional summary is useful for activity analysis but cannot replace the information contained in native satellite pixels.

### G. Independent validation is not automatically ground truth

Reference sources can have different acquisition times, resolutions, algorithms, and detection limitations.

### H. Harmonization is not the same as perfect agreement

A successful methodology should provide a more interpretable and scientifically defensible comparison. It should not be designed merely to force MODIS and VIIRS measurements to become numerically identical.

---

## 7.13 Final Methodology Summary

The proposed approach develops from a simple baseline into a more comprehensive sensor-aware comparison system.

| Stage | Main purpose | Key result |
| --- | --- | --- |
| Baseline distance/time matching | Identify nearby observations. | Baseline candidate pairs. |
| Footprint-aware candidate matching | Evaluate real spatial overlap. | Geometry-supported candidates. |
| Many-to-many association | Preserve multiple qualifying relationships. | Candidate graph and ambiguity information. |
| FRP observation-operator comparison | Account for sensor detection and retrieval characteristics. | Sensor-aware FRP comparison. |
| Common-grid activity analysis | Compare regional and temporal patterns consistently. | Coverage-aware activity summaries. |
| Evidence and uncertainty | Establish how reliable and reproducible results are. | Validated, traceable results with documented limitations. |

The central methodological principle is:

**Do not harmonize away the differences between MODIS and VIIRS. Identify, quantify, and account for those differences while preserving the original observations.**

A scientifically useful harmonization framework should explain not only where the sensors agree, but also why they disagree, whether both sensors had an opportunity to observe the same area, and how much confidence can be placed in the resulting comparison.

---

## References

[1] Sofiev, M., and Kouznetsov, R. (2026). *Observation operator and detection limits for MODIS and VIIRS Fire Radiative Power products.* Geoscientific Model Development, 19, 10123–10142.

[https://doi.org/10.5194/gmd-19-10123-2026](https://doi.org/10.5194/gmd-19-10123-2026)

[2] Li, F., Zhang, X., Kondragunta, S., and Csiszar, I. (2018). *Comparison of Fire Radiative Power Estimates From VIIRS and MODIS Observations.* Journal of Geophysical Research: Atmospheres, 123, 4545–4563.

[https://doi.org/10.1029/2017JD027823](https://doi.org/10.1029/2017JD027823)

[3] Giglio, L., Schroeder, W., and Justice, C. O. (2016). *The collection 6 MODIS active fire detection algorithm and fire products.* Remote Sensing of Environment.

[https://doi.org/10.1016/j.rse.2016.02.054](https://doi.org/10.1016/j.rse.2016.02.054)

[4] Schroeder, W., et al. (2014). *The New VIIRS 375 m active fire detection data product: Algorithm description and initial assessment.* Remote Sensing of Environment.

[https://doi.org/10.1016/j.rse.2013.12.008](https://doi.org/10.1016/j.rse.2013.12.008)

[5] Ichoku, C., and Kaufman, Y. J. (2005). *A Method to Derive Smoke Emission Rates From MODIS Fire Radiative Energy Measurements.* IEEE Transactions on Geoscience and Remote Sensing.

[https://doi.org/10.1109/TGRS.2005.857328](https://doi.org/10.1109/TGRS.2005.857328)

[6] FRP_OOp — MODIS and VIIRS observation-operator implementation and supporting data.

[https://github.com/fmidev/FRP_OOp](https://github.com/fmidev/FRP_OOp)

[https://doi.org/10.5281/ZENODO.18339604](https://doi.org/10.5281/ZENODO.18339604)

# 8. Evaluation and Experimental Design

## 8.1 Introduction

Evaluation and experimental design determine whether the proposed MODIS–VIIRS harmonization methodology produces scientifically meaningful and reproducible results.

The objective is not simply to demonstrate that the software can ingest satellite files, generate candidate matches, calculate FRP, or display fire activity on a map. The objective is to establish whether the proposed methods improve the quality, interpretation, and reliability of cross-sensor comparisons.

The evaluation must address the following questions:

1. Does the footprint-aware method identify better spatial-temporal candidate associations than the baseline distance/time method?
2. Does many-to-many association preserve useful relationships that would be lost through forced one-to-one matching?
3. Does the FRP observation-operator approach improve the comparability of MODIS and VIIRS measurements?
4. Does observation-opportunity information distinguish valid non-detections from missing or unsuitable observations?
5. Are common-grid activity summaries stable across different spatial and temporal resolutions?
6. How sensitive are the results to the selected parameters and processing assumptions?
7. Can the results be independently evaluated and reproduced?

### 8.1.1 Main evaluation objectives

| Objective | What we need to establish |
| --- | --- |
| Data reliability | Were the correct products imported and interpreted? |
| Matching performance | Are the candidate associations spatially and temporally defensible? |
| Measurement comparability | Does the FRP method improve sensor-aware comparison? |
| Opportunity accuracy | Are valid observations distinguished from cloud-obscured and uncovered areas? |
| Analytical stability | Do conclusions remain reasonably consistent across parameter settings? |
| Component contribution | Does each major methodological component provide measurable value? |
| Independent validation | Do results agree with suitable external evidence? |
| Reproducibility | Can another researcher repeat the processing and obtain the same results? |

### 8.1.2 Evaluation philosophy

The system must not be evaluated using only MODIS–VIIRS agreement.

For example, suppose both satellites fail to detect a small fire. Their outputs may agree, but this agreement does not establish that the detection system is accurate.

Similarly, two satellites may report different FRP values because their observation conditions differ. Their disagreement does not automatically mean that one instrument is incorrect.

We therefore need different evaluation methods for different scientific tasks.

| Scientific task | Appropriate evaluation question |
| --- | --- |
| Detection comparison | Did the sensor identify the reference fire activity? |
| Candidate matching | Did the matching method identify the correct observation relationships? |
| FRP comparison | How closely do the measurements represent a comparable reference quantity? |
| Observation opportunity | Was the study area actually observable under suitable conditions? |
| Common-grid analysis | Are the resulting spatial and temporal patterns stable and meaningful? |

A single accuracy percentage cannot adequately evaluate all these tasks.

---

## 8.2 Study-Area Selection

### 8.2.1 Why study-area selection matters

A satellite active-fire algorithm may behave differently across geographical regions.

Fire characteristics and observation conditions vary according to:

- Vegetation and land-cover type.
- Fire size and intensity.
- Agricultural and industrial activity.
- Terrain and elevation.
- Atmospheric conditions.
- Cloud frequency.
- Seasonal fire patterns.
- Satellite viewing geometry.
- Daytime and nighttime conditions.

A methodology tested in only one geographical environment may not perform equally well in other environments.

Therefore, study-area selection should be based on scientific requirements rather than simply choosing a region where a large number of fire detections are available.

### 8.2.2 Recommended selection criteria

| Criterion | Why it matters | What to look for |
| --- | --- | --- |
| Fire occurrence | Provides enough observations for evaluation. | Frequent and documented active-fire activity. |
| Sensor overlap | Both sensors must observe the selected area. | Suitable MODIS and VIIRS temporal and spatial coverage. |
| Product availability | Required data must be obtainable. | Complete granules and compatible product versions. |
| Fire diversity | Different fire characteristics test the method more rigorously. | Small agricultural fires, large wildfires, and different fire intensities. |
| Land-cover diversity | Background characteristics influence fire detection. | Forest, grassland, shrubland, and agricultural land. |
| Viewing geometry | Pixel footprints and detection characteristics vary across the swath. | Near-nadir and off-nadir observations. |
| Cloud conditions | Cloud obscuration affects observation opportunity. | Periods with both good and poor viewing conditions. |
| Independent references | Validation requires evidence beyond the two sensors being compared. | Airborne, ground, ASTER, or suitable high-resolution imagery. |
| Temporal coverage | Enables repeated observations and seasonal evaluation. | A period with sufficient overlapping acquisitions. |
| Data accessibility | Research must be reproducible. | Accessible imagery, metadata, and supporting records. |

### 8.2.3 Recommended study-area strategy

A multi-region design is scientifically preferable when sufficient data and validation resources are available.

Three broad types of study environments can be considered:

#### **A. Agricultural-fire environment**

Useful for examining relatively small and spatially fragmented fire activity.

Examples of research questions:

- How does the system handle small, scattered fire detections?
- How does footprint overlap affect candidate matching?
- How do sensor detection limits affect the comparison?

#### **B. Forest or dense-vegetation environment**

Useful for examining larger and more spatially complex fire events.

Examples:

- How does matching behave when fires cover large areas?
- How do smoke and cloud conditions affect observation opportunity?
- Can the methodology distinguish multiple nearby fire detections?

#### **C. Grassland or savanna environment**

Useful for examining spatially extensive and seasonally varying fire activity.

Examples:

- How do sensor comparisons behave across larger burning areas?
- How does common-grid resolution influence regional activity estimates?
- How do repeated observations affect FRP summaries?

These are proposed study-environment categories. The actual locations should be selected only after checking the availability of suitable MODIS, VIIRS, and independent reference data.

### 8.2.4 Pilot study versus expanded study

The project should use two stages of geographical testing.

| Stage | Design | Main objective |
| --- | --- | --- |
| Pilot | One manageable region and a limited period | Verify the full processing and evaluation workflow. |
| Expanded | Multiple contrasting regions and periods | Test whether the methodology generalizes across fire environments. |

For the pilot, the priority should be data completeness and the availability of useful reference observations, not maximum geographical area.

Once the pilot has been completed successfully, the same workflow can be extended to additional regions.

### 8.2.5 Temporal-period selection

The observation period must provide a suitable overlap between the selected MODIS and VIIRS products.

The selection process should consider:

- Common acquisition dates.
- Availability of all required product versions.
- Sensor operating periods.
- Number of valid observations.
- Fire-season coverage.
- Day and night observations.
- Availability of independent reference imagery.

Product versions must be recorded explicitly. Different collections should not be mixed without documenting why and evaluating the effect of that choice.

For example, a study using MODIS Collection 6.1 and VIIRS Collection 2 must record the exact products and platform identifiers included.

### 8.2.6 Study-area documentation

For each selected area, maintain a study-area record.

| Field | Description |
| --- | --- |
| `study_area_id` | Unique study-area identifier. |
| `study_area_name` | Geographic name. |
| `country` | Country or region. |
| `geometry` | Study-area boundary. |
| `land_cover` | Major land-cover types. |
| `fire_environment` | Broad fire-regime description. |
| `start_date` | Beginning of study period. |
| `end_date` | End of study period. |
| `products_used` | Selected MODIS and VIIRS products. |
| `reference_sources` | Independent data sources available. |
| `selection_reason` | Scientific justification for selecting the area. |

---

## 8.3 Baseline Experiments

### 8.3.1 Purpose

Baseline experiments establish the reference performance against which the proposed methods will be compared.

Without a baseline, it would be difficult to establish whether footprint-aware matching, observation operators, or opportunity-aware analysis actually improve the results.

The project should not begin with only its most advanced proposed method. It should first establish what the simpler methods produce.

### 8.3.2 Experiment 0 — Data and pipeline verification

**Objective:** Verify that the input files are correctly processed before conducting scientific experiments.

Tasks:

- Import the selected MODIS and VIIRS files.
- Verify product identifiers and collections.
- Confirm that timestamps and coordinates are correctly decoded.
- Compare extracted record counts with source metadata or an independent inspection.
- Verify that original FRP and quality fields are preserved.
- Confirm that repeated imports do not create unintended duplicates.
- Check whether processing results can be reproduced from the same inputs.

Expected outputs:

- Ingestion report.
- Raw-file manifest.
- Observation counts.
- Data-quality report.
- Processing-run record.

This experiment establishes pipeline correctness, not scientific accuracy.

### 8.3.3 Experiment 1 — Individual sensor characterization

**Objective:** Understand the characteristics of each sensor independently before comparing their observations.

For MODIS and VIIRS separately, calculate:

| Variable | Analysis |
| --- | --- |
| Total detection records | Number of fire observations. |
| Valid records | Number passing selected QC rules. |
| FRP distribution | Minimum, median, mean, maximum, and percentiles. |
| Confidence distribution | Distribution using the native product confidence scheme. |
| Spatial distribution | Distribution across the study area. |
| Temporal distribution | Distribution by acquisition time and date. |
| Day/night distribution | Detection and measurement statistics by lighting condition. |
| Observation coverage | Available spatial and temporal coverage. |
| Quality distribution | Distribution of source-specific QA conditions. |

The objective is to identify differences in the datasets before attempting harmonization.

### 8.3.4 Experiment 2 — Baseline distance/time matching

**Objective:** Establish a benchmark for cross-sensor candidate association.

The initial experiment uses the implemented Haversine-based distance and acquisition-time method.

Example configuration:

| Parameter | Baseline value |
| --- | --- |
| Maximum centre distance | 2 km |
| Maximum time difference | 30 minutes |

These are exploratory starting values.

Record:

- Number of MODIS observations.
- Number of VIIRS observations.
- Number of candidate relationships.
- Number of unmatched observations.
- Number of observations with multiple candidates.
- Distance distribution.
- Temporal-difference distribution.

### 8.3.5 Experiment 3 — Footprint-aware matching

**Objective:** Compare the footprint-aware method against the baseline.

Use the same input observations and temporal conditions.

Compare:

- Number of candidate relationships.
- Number of overlapping footprint pairs.
- IoU distribution.
- Smaller-footprint overlap distribution.
- Boundary-distance distribution.
- Number of unmatched observations.
- Number of ambiguous relationships.

The experiment must report whether any change in candidate count represents an improvement supported by reference evidence.

A higher number of matches is not automatically better, and a lower number is not automatically worse.

### 8.3.6 Experiment 4 — FRP comparison baseline

**Objective:** Establish the original MODIS–VIIRS FRP relationship before applying observation operators.

Perform at least three comparisons:

1. Original MODIS FRP against original VIIRS FRP for the selected comparable observations.
2. FRP comparison after applying the selected quality-control requirements.
3. FRP comparison after applying the observation-operator method, where its required inputs and supported product configurations are available.

Report the results separately.

This allows us to understand whether any observed improvement is associated with quality filtering, observation operators, or both.

### 8.3.7 Experiment 5 — Observation-opportunity baseline

**Objective:** Determine how many apparent cross-sensor disagreements can be classified using observation-opportunity information.

Compare two approaches:

**Basic approach:** Treat the absence of a corresponding fire detection as an unmatched observation.

**Opportunity-aware approach:** Classify the other sensor's area and time as validly observed, cloud-obscured, outside coverage, invalid, or unknown wherever the data supports that distinction.

Report the number and proportion of unmatched cases that can be explained by differences in observation opportunity.

### 8.3.8 Baseline experiment summary

| Experiment | Baseline method | Main output |
| --- | --- | --- |
| 0 | Data validation | Pipeline correctness report. |
| 1 | Individual sensor analysis | Sensor characterization. |
| 2 | Distance/time matching | Candidate-association baseline. |
| 3 | Footprint-aware comparison | Geometry-based matching results. |
| 4 | Original FRP comparison | Measurement baseline. |
| 5 | Basic opportunity comparison | Unmatched detection baseline. |

---

## 8.4 Matching Validation

### 8.4.1 Purpose

Matching validation determines whether the proposed system identifies genuine spatial-temporal relationships between MODIS and VIIRS observations.

A candidate relationship generated by an algorithm is not automatically correct.

Therefore, a suitable reference dataset or carefully constructed reference sample is needed to determine whether the candidate relationships are defensible.

### 8.4.2 Define the validation unit

Before calculating accuracy metrics, the unit of validation must be specified.

Possible units include:

- Individual MODIS–VIIRS candidate edges.
- Individual satellite observation records.
- Spatially and temporally defined fire regions.
- Reference fire clusters.
- Granule-level comparison units.

These units must not be mixed when calculating statistics.

For example, if one MODIS observation has five VIIRS candidates, counting all five candidate edges as five independent observations may distort the evaluation.

The methodology should distinguish edge-level matching accuracy from observation-level or event-level performance.

### 8.4.3 Construct a reference sample

A reference sample can be assembled using suitable high-resolution satellite imagery, airborne thermal imagery, and documented ground or field observations.

For each sampled comparison, determine whether the relevant MODIS and VIIRS detections are:

- Spatially consistent with the same reference fire activity.
- Associated with different fire activity.
- Not verifiable because of missing, cloud-obscured, or temporally unsuitable reference information.

A separate `UNVERIFIABLE` category is important. An unavailable reference observation should not automatically be labelled as a false match.

### 8.4.4 Positive and negative examples

A useful matching evaluation must include both positive and negative cases.

**Positive examples**

Cases where independent reference evidence supports a shared fire location and compatible observation time.

**Negative examples**

Cases where candidate observations refer to different fire activity, despite being geographically or temporally close.

Negative examples should include difficult cases, such as:

- Two separate nearby fires.
- Multiple fires within one large MODIS footprint.
- Closely spaced agricultural burning events.
- Different fires observed at different times.
- Adjacent but non-overlapping footprint geometries.

Only testing easy positive examples can make the method appear more accurate than it really is.

### 8.4.5 Matching performance metrics

**A. True positive (TP)**

A candidate association that is supported by the reference evidence.

**B. False positive (FP)**

A candidate association that the reference evidence indicates is incorrect.

**C. False negative (FN)**

A reference-supported relationship that the method failed to identify.

**D. True negative (TN)**

A non-association correctly rejected under the defined validation sampling design.

Not every large-scale matching study can enumerate all true negatives. Therefore, specificity should only be reported when the negative sampling design genuinely supports its calculation.

#### Precision

$Precision=\frac{TP}{TP+FP}$

Precision measures how many generated candidate associations are supported by the reference data.

#### Recall

$Recall=\frac{TP}{TP+FN}$

Recall measures how many reference-supported relationships were identified by the algorithm.

#### F1-score

$F1=2\times\frac{Precision\times Recall}{Precision+Recall}$

The F1-score balances precision and recall.

Additional metrics may include:

| Metric | Purpose |
| --- | --- |
| Candidate coverage | Proportion of eligible observations with at least one candidate. |
| Ambiguity rate | Proportion of observations with multiple qualifying candidates. |
| False association rate | Proportion of evaluated candidate associations that are incorrect. |
| Unmatched rate | Proportion of eligible observations without qualifying candidates. |
| Reference overlap | Spatial relationship between candidate footprints and reference fire geometry. |

### 8.4.6 Geometric validation

Where independent reference fire masks or polygons are available, compare the satellite footprints and candidate groups against the reference geometries.

Possible measures include:

- Intersection over Union.
- Intersection area.
- Smaller-reference or smaller-footprint overlap.
- Boundary distance.
- Distance between candidate and reference centroids.

The interpretation depends on the purpose of the experiment. A candidate footprint can partially intersect a reference fire perimeter without its centre lying inside it.

Therefore, geometric validation should retain more than one spatial measure.

### 8.4.7 Baseline-versus-proposed comparison

The following comparison should use the same input observations and reference sample:

| Measure | Baseline distance/time | Footprint-aware method |
| --- | --- | --- |
| Precision | Calculate | Calculate |
| Recall | Calculate | Calculate |
| F1-score | Calculate | Calculate |
| Ambiguity rate | Calculate | Calculate |
| Candidate coverage | Calculate | Calculate |
| Geometric consistency | Calculate | Calculate |

The proposed method should be considered more useful only when its results demonstrate a meaningful improvement or a justified trade-off.

For example, a method that increases recall but also produces many false associations must be evaluated carefully.

---

## 8.5 FRP Evaluation

### 8.5.1 Purpose

FRP evaluation examines whether the proposed measurement-comparison method provides a more defensible comparison of MODIS and VIIRS Fire Radiative Power.

It must distinguish two questions:

1. Do the two sensors report similar FRP values?
2. Do their reported FRP values agree with a suitable independent reference of fire radiative power?

The first measures cross-sensor consistency. The second provides evidence of measurement accuracy.

Cross-sensor agreement alone cannot establish absolute accuracy.

### 8.5.2 Three levels of FRP evaluation

**Level 1 — Original measurement comparison**

Compare native MODIS and VIIRS FRP measurements for the selected spatial-temporal comparison units.

Record:

- MODIS FRP.
- VIIRS FRP.
- Sensor and platform.
- Pixel area.
- Acquisition time.
- Day/night condition.
- Relevant QA information.

**Level 2 — Observation-operator comparison**

Apply the appropriate published observation operators to the relevant data.

Compare:

- Original FRP values.
- Pixel-operator comparison results.
- Grid-operator comparison results, where applicable.
- Symmetric cross-sensor comparison results.

Use the same comparison sample and clearly document all filtering.

**Level 3 — Independent FRP evaluation**

Where suitable reference FRP measurements exist, compare the satellite-derived estimates with independent radiometric observations.

Potential reference sources include:

- Airborne thermal infrared measurements.
- Field campaigns using appropriate fire-radiative measurement methods.
- Suitable radiometrically characterised reference sources.
- Near-coincident independent satellite observations, where their limitations are documented.

### 8.5.3 FRP comparison metrics

#### A. Mean bias

$Bias=\frac{1}{n}\sum_{i=1}^{n}(V_i-M_i)$

Where:

- $V_i$ = VIIRS FRP.
- $M_i$ = MODIS FRP.
- $n$ = number of valid comparison units.

A positive bias indicates higher VIIRS FRP on average under the selected comparison definition.

#### B. Mean absolute error

$MAE=\frac{1}{n}\sum_{i=1}^{n}|V_i-M_i|$

#### C. Root mean square error

$RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(V_i-M_i)^2}$

RMSE places greater emphasis on large differences.

#### D. Relative difference

A possible symmetric relative-difference measure is:

$RD_i=\frac{2(V_i-M_i)}{|V_i|+|M_i|}\times100$

This metric is undefined when both FRP values are zero. Very small values can also make the measure unstable.

Such records should be handled separately and the chosen rule documented.

#### E. Correlation

Pearson or Spearman correlation can describe the relationship between the two sets of measurements.

However, correlation does not measure agreement.

Two sensors can show a strong correlation while one consistently reports higher values than the other.

Therefore, correlation should be reported alongside bias and error statistics.

### 8.5.4 FRP comparison experiment matrix

| Experiment | MODIS data | VIIRS data | Purpose |
| --- | --- | --- | --- |
| FRP-E1 | Original | Original | Establish raw sensor relationship. |
| FRP-E2 | QA-filtered | QA-filtered | Evaluate the effect of quality requirements. |
| FRP-E3 | Operator processed | Operator processed | Assess sensor-aware comparison. |
| FRP-E4 | Aggregated | Aggregated | Assess common-grid FRP relationships. |
| FRP-E5 | Satellite estimate | Independent radiometric reference | Evaluate measurement accuracy where suitable reference data exist. |

The same spatial-temporal sample should be used when comparing methods, except where a method requires additional input information. Any sample reduction must be reported.

### 8.5.5 Pseudo-static sources

Stable thermal anomalies, such as suitable gas flares, may be used to investigate retrieval consistency and sensor response under relatively stable conditions.

NASA's VIIRS validation documentation describes the use of gas flares as pseudo-static thermal anomalies for FRP evaluation, alongside airborne and ground reference campaigns.

However, a gas flare is not a complete substitute for a wildfire reference. It does not reproduce every characteristic of a changing wildland fire, including combustion behaviour, changing geometry, smoke, and fuel conditions.

Therefore, pseudo-static sources should supplement, not replace, suitable fire-event validation.

### 8.5.6 FRP uncertainty reporting

Each FRP comparison should report:

- Number of valid comparison units.
- Sensor and platform.
- Product and collection.
- Acquisition-time difference.
- Pixel-area distribution.
- Day/night distribution.
- Applied quality requirements.
- Observation-operator configuration.
- Mean bias.
- MAE and RMSE.
- Correlation, where used.
- Confidence intervals, where statistically justified.

Repeated observations of the same fire or granule are not necessarily independent. Uncertainty estimation should account for spatial and temporal dependence.

---

## 8.6 Observation-Opportunity Evaluation

### 8.6.1 Purpose

Observation-opportunity evaluation determines whether the proposed system correctly distinguishes between different reasons for an absent fire detection.

The most important distinction is between:

- A valid observation without a detected fire.
- An area that was not observed.
- An area obscured by clouds.
- An observation that was acquired but unsuitable for the selected analysis.
- An area for which opportunity cannot be determined.

These conditions must not be grouped into one generic `NO_FIRE` state.

### 8.6.2 Reference opportunity information

The evaluation should use source information that describes the satellite swath, pixel validity, cloud conditions, and quality flags.

For each sensor, the reference opportunity state should be constructed independently of the fire-detection list wherever possible.

The system should distinguish the following states:

| State | Meaning |
| --- | --- |
| `DETECTED` | A suitable valid observation produced a fire detection. |
| `VALID_NO_DETECTION` | The area was validly observed without a fire classification. |
| `CLOUD_OBSCURED` | Cloud conditions prevented a suitable surface observation. |
| `INVALID_QUALITY` | The observation failed the selected quality requirements. |
| `NOT_COVERED` | The area was outside the relevant observation coverage. |
| `UNKNOWN` | Available information is insufficient. |

### 8.6.3 Evaluation procedure

1. Select a defined spatial and temporal evaluation unit.
2. Obtain full product-level observation and quality information.
3. Identify satellite coverage.
4. Identify valid observations.
5. Identify cloud-obscured or invalid observations.
6. Identify fire detections within valid observations.
7. Compare the system's opportunity classification against the reference classification.
8. Record disagreements and their causes.

### 8.6.4 Opportunity evaluation metrics

#### **A. Coverage-area agreement**

Compare the system's coverage geometry with the reference coverage geometry.

$IoU_{coverage}=\frac{Area(C_{system}\cap C_{reference})}{Area(C_{system}\cup C_{reference})}$

This measures the spatial overlap between the estimated and reference coverage areas.

#### **B. Valid-area fraction error**

$E_{valid}=\left|\beta_{system}-\beta_{reference}\right|$

Where (\beta) represents the valid observed-area fraction under the same area and time convention.

#### **C. Opportunity-state confusion matrix**

Construct a confusion matrix comparing the system's predicted state with the reference state.

For example:

| Reference \ Predicted | Valid observed | Cloud obscured | Not covered | Unknown |
| --- | --- | --- | --- | --- |
| Valid observed | Calculate | Calculate | Calculate | Calculate |
| Cloud obscured | Calculate | Calculate | Calculate | Calculate |
| Not covered | Calculate | Calculate | Calculate | Calculate |
| Unknown | Evaluate separately | Evaluate separately | Evaluate separately | Evaluate separately |

The actual matrix should include the full set of supported states, including invalid quality and fire detection where appropriate.

Unknown reference states should not be counted as confirmed correct predictions.

### 8.6.5 Cross-sensor disagreement analysis

After opportunity evaluation, cross-sensor disagreements should be divided into meaningful categories.

For example:

| MODIS | VIIRS | Interpretation |
| --- | --- | --- |
| Detected | Detected | Potential agreement. |
| Detected | Valid no-detection | Potential detection disagreement. |
| Detected | Cloud obscured | VIIRS opportunity limitation. |
| Detected | Not covered | No comparable VIIRS coverage. |
| Valid no-detection | Valid no-detection | Both observed without detection. |
| Valid no-detection | Detected | Potential detection disagreement. |

The opportunity module should provide evidence for interpreting detection differences rather than automatically declaring one sensor incorrect.

### 8.6.6 Expected result

The main expected result is a quantified change in how many unmatched observations can be classified meaningfully.

For example, the evaluation may demonstrate that a subset of apparent disagreements occurred where the other satellite was cloud-obscured or outside its observation coverage.

The actual proportions must come from the data. They must not be estimated or assumed in advance.

---

## 8.7 Sensitivity Analysis

### 8.7.1 Purpose

Sensitivity analysis evaluates how the results change when important processing parameters are varied.

Satellite matching is influenced by threshold selection, footprint representation, quality requirements, and grid resolution.

A methodology that only works under one narrowly selected configuration may not be robust.

### 8.7.2 Matching parameter sensitivity

The existing exploratory parameter grid provides a useful starting point.

| Parameter | Example values |
| --- | --- |
| Maximum centre distance | 0.5, 1, 2, 5 km |
| Maximum temporal difference | 5, 15, 30, 60 minutes |
| Minimum IoU | Several experimentally selected values |
| Smaller-footprint overlap | Several experimentally selected values |
| Boundary-distance threshold | Several experimentally selected values |

These values are intended for controlled experiments.

They are not universal physical limits and must be justified using the study area, geolocation characteristics, and validation results.

### 8.7.3 Additional sensitivity parameters

| Component | Parameter to vary |
| --- | --- |
| Quality control | Selected QA filters. |
| Opportunity | Minimum valid-area fraction. |
| FRP operator | Applicable operator configuration and assumptions. |
| Common grid | Grid resolution and alignment. |
| Temporal analysis | Daily, weekly, and monthly aggregation. |
| Geometry | Exact footprint polygons versus labelled centre-based fallback. |
| Day/night | Separate versus combined analysis. |
| Viewing geometry | Near-nadir versus off-nadir observations. |

### 8.7.4 Procedure

For each parameter combination:

1. Use the same input dataset.
2. Record the exact configuration.
3. Run the processing pipeline.
4. Calculate the selected evaluation metrics.
5. Store the outputs independently.
6. Compare the results across parameter combinations.
7. Identify conclusions that remain stable and those that change substantially.

### 8.7.5 Sensitivity-analysis outputs

For matching:

- Candidate-association count.
- Precision and recall.
- F1-score.
- Ambiguity rate.
- Unmatched-observation count.

For FRP:

- Mean bias.
- MAE.
- RMSE.
- Relative difference.
- Correlation.
- FRP distribution.

For observation opportunity:

- Valid observed-area fraction.
- Coverage agreement.
- Opportunity-state classification accuracy.

For common-grid analysis:

- Fire-pixel density.
- FRP summaries.
- Regional activity patterns.
- Coverage-normalized statistics.

### 8.7.6 Visualizing sensitivity

Useful visualizations include:

**A. Spatial-temporal sensitivity heatmap**

Show how the number of candidate associations or F1-score changes across distance and time thresholds.

**B. FRP error curve**

Show how MAE or RMSE changes across selected operator or filtering configurations.

**C. Grid-resolution comparison**

Compare regional fire-activity summaries across different grid sizes.

**D. Opportunity sensitivity chart**

Show how the number of valid observation units changes when different quality or coverage criteria are applied.

### 8.7.7 Interpretation

A robust result should not depend entirely on one arbitrary threshold.

If a small threshold change produces a large change in candidate count or evaluation accuracy, that sensitivity must be reported.

The purpose is not to find parameters that produce the largest number of matches. It is to find parameter choices supported by evidence and to show how much the conclusions depend on them.

---

## 8.8 Ablation Study

### 8.8.1 What is an ablation study?

An ablation study investigates the contribution of individual components by removing or replacing them while keeping the rest of the evaluation as comparable as possible.

It answers:

**Which components of our proposed methodology actually contribute to the final results?**

Ablation is particularly important because our system contains multiple scientific processing components.

If the final method performs better than the baseline, we should determine which components contribute to that improvement.

### 8.8.2 Full methodology

The full proposed methodology contains:

1. Product-aware quality control.
2. Observation-opportunity representation.
3. Footprint-aware matching.
4. Many-to-many association.
5. FRP observation operators.
6. Common-grid aggregation.

This configuration acts as the main experimental reference.

### 8.8.3 Proposed ablation configurations

| Experiment | Component removed or replaced | What it tests |
| --- | --- | --- |
| A0 — Full methodology | No component removed | Main proposed approach. |
| A1 — No footprint geometry | Use centre-distance matching | Contribution of pixel-footprint information. |
| A2 — No temporal constraint | Remove time compatibility rule for a controlled comparison | Contribution of temporal matching. |
| A3 — One-to-one association | Force one-to-one matching | Information lost through restrictive assignment. |
| A4 — No opportunity layer | Ignore coverage and cloud states | Contribution of opportunity-aware interpretation. |
| A5 — No FRP operator | Use original FRP directly | Contribution of sensor-aware FRP analysis. |
| A6 — No product-aware QC | Use a reduced validation configuration | Contribution of quality-control requirements. |
| A7 — Centroid grid assignment | Replace footprint-based allocation | Contribution of geometry-aware aggregation. |

Some ablations may intentionally produce scientifically weaker or less realistic results. Their purpose is to measure what changes when a component is unavailable.

For example, removing the temporal constraint may generate many more candidate relationships, but these additional relationships are not necessarily useful.

### 8.8.4 Ablation evaluation metrics

| Component tested | Main metrics |
| --- | --- |
| Footprint geometry | Matching precision, recall, F1, overlap agreement. |
| Temporal constraint | False candidate rate and candidate quality. |
| Many-to-many association | Candidate relationships retained and ambiguity information. |
| Observation opportunity | Opportunity classification and interpretation of disagreements. |
| FRP operator | FRP bias, MAE, RMSE, and agreement statistics. |
| Product-aware QC | Number of invalid records included and evaluation performance. |
| Footprint-based aggregation | Grid-level spatial allocation and activity-summary stability. |

### 8.8.5 Fair ablation rules

To make the results meaningful:

- Use the same study areas and source observations.
- Use the same reference sample.
- Keep unaffected parameters constant.
- Change only the selected component where possible.
- Record differences in eligible sample sizes.
- Re-run the complete pipeline for each configuration.
- Report all configurations, including results that do not improve.

An ablation that removes a component may also change which observations are eligible for evaluation. This sample difference must be recorded so that apparent improvement or degradation is not caused merely by evaluating different data.

### 8.8.6 Presenting ablation results

A useful result table is:

| Configuration | Precision | Recall | F1 | FRP MAE | Opportunity accuracy |
| --- | --- | --- | --- | --- | --- |
| Full methodology | To calculate | To calculate | To calculate | To calculate | To calculate |
| No footprint geometry | To calculate | To calculate | To calculate | — | — |
| One-to-one association | To calculate | To calculate | To calculate | — | — |
| No opportunity layer | — | — | — | — | To calculate |
| No FRP operator | — | — | — | To calculate | — |

A dash means the metric is not relevant to that particular ablation.

The actual results must be generated from experiments. No performance improvement should be claimed before measurement.

---

## 8.9 Independent Reference Data

### 8.9.1 Why independent references are essential

A satellite product should not be considered accurate merely because it agrees with another satellite product.

If MODIS and VIIRS are compared against each other, their agreement provides evidence of consistency, but it does not necessarily establish that either one correctly represents the actual fire.

Independent reference observations are needed to evaluate their detection and measurement behaviour.

### 8.9.2 Potential reference sources

#### **A. ASTER imagery**

The Advanced Spaceborne Thermal Emission and Reflection Radiometer provides higher-spatial-resolution thermal and other imagery that has been used in active-fire product validation.

Potential use:

- Reference fire masks.
- Sub-pixel fire-pattern assessment.
- Evaluation of fire detections within larger satellite footprints.

Limitations:

- Limited temporal coverage.
- Acquisition-time differences.
- Availability of sufficiently coincident scenes.
- Its own spatial and detection limitations.

#### **B. Airborne thermal infrared data**

Airborne fire-mapping observations can provide detailed thermal reference information.

Potential use:

- Fire-perimeter comparison.
- Assessment of spatially related detections.
- Evaluation of active fire locations and extent.
- Selected FRP evaluation, where calibrated radiometric measurements are available.

Limitations include limited geographical coverage and the need for temporal coincidence.

#### **C. Ground and field campaign data**

Documented field campaigns and ground observations can provide independent information about fire occurrence and characteristics.

Potential use:

- Confirming whether a documented fire was present.
- Evaluating selected detection cases.
- Supporting the interpretation of ambiguous observations.

Ground observations may not provide complete spatial coverage of a satellite footprint and may not provide directly comparable FRP measurements.

#### **D. Landsat 8 and Landsat 9**

Landsat imagery can support higher-resolution geographical and burned-area investigations.

Potential use:

- Burn-scar mapping.
- Fire-perimeter assessment.
- Contextual investigation of selected events.
- Supporting reference-data construction.

Limitations:

- Acquisition times may not align with MODIS and VIIRS overpasses.
- Cloud cover may prevent useful interpretation.
- Burned-area evidence is not equivalent to a direct instantaneous active-fire or FRP measurement.

#### **E. Sentinel-2**

Sentinel-2 provides higher-spatial-resolution optical information that can support fire-perimeter and burned-area investigations.

Potential use:

- Mapping burned patches.
- Examining spatial context around selected observations.
- Identifying evidence of fire-related land-surface change.

Limitations:

- It does not provide a direct equivalent of the thermal FRP retrieval being evaluated.
- Cloud and temporal differences must be addressed.
- Burned-area observations should not be treated as exact active-fire reference observations at the satellite overpass time.

#### **F. Sentinel-3 and other independent thermal observations**

Other suitable thermal satellite sources may provide complementary observations for selected study periods.

Their spatial resolution, acquisition time, retrieval method, and detection characteristics must be considered before using them as reference data.

### 8.9.3 Reference-source suitability matrix

| Reference source | Detection validation | Spatial matching validation | FRP validation | Burned-area/context validation |
| --- | --- | --- | --- | --- |
| ASTER | Strong potential | Strong potential | Conditional on radiometric suitability | Useful context |
| Airborne thermal mapping | Strong potential | Strong potential | Potentially strong with calibrated radiometry | Strong potential |
| Ground/field campaigns | Useful for selected cases | Limited spatial coverage | Conditional on measurement method | Event context |
| Landsat 8/9 | Indirect/contextual | Useful for fire-perimeter context | Not a direct FRP reference | Strong potential |
| Sentinel-2 | Indirect/contextual | Useful for fire-perimeter context | Not a direct FRP reference | Strong potential |
| Sentinel-3 or other thermal sources | Complementary | Conditional | Conditional | Contextual |

The word *potential* is deliberate. The suitability of a reference source depends on the exact acquisition, product, temporal separation, and intended evaluation metric.

### 8.9.4 Avoid circular validation

The same data used to construct a satellite product should not automatically be treated as independent validation of that product.

For example, FireCCI 5.1 is a burned-area product based on MODIS information, including MODIS surface-reflectance and active-fire inputs.

It can provide useful additional burned-area and temporal context, but it should not be described as a fully independent reference for validating MODIS active-fire observations.

Similarly, FIRMS MODIS and VIIRS detections cannot be treated as independent ground truth for those same satellite products.

### 8.9.5 Reference-data selection procedure

For each candidate reference dataset:

1. Confirm the source and product version.
2. Determine its spatial resolution.
3. Determine its acquisition time.
4. Identify whether it measures active fire, burned area, temperature, or another quantity.
5. Check cloud and atmospheric conditions.
6. Assess its geographical coverage.
7. Determine whether it is independent of the satellite product being evaluated.
8. Define the exact evaluation purpose.
9. Record known limitations.
10. Assign a reference-quality status.

### 8.9.6 Reference-data status

A proposed internal reference classification is:

| Status | Meaning |
| --- | --- |
| `REFERENCE_SUPPORTED` | The selected reference provides suitable evidence for the evaluation. |
| `PARTIALLY_SUPPORTED` | Some evidence is available, but relevant limitations remain. |
| `TEMPORALLY_UNSUITABLE` | Temporal separation is too large for the intended comparison. |
| `CLOUD_OBSCURED` | The reference is not interpretable because of cloud or related conditions. |
| `INDEPENDENCE_LIMITED` | The reference is not fully independent of the product under evaluation. |
| `UNVERIFIABLE` | Evidence is insufficient for a defensible conclusion. |

This prevents weak reference cases from being treated as confirmed validation labels.

---

## 8.10 Reproducibility

### 8.10.1 What is reproducibility?

Reproducibility means another researcher should be able to repeat the same processing using the same data, software, configuration, and method versions and obtain consistent results.

A scientific result without its source data and processing history is difficult to verify.

Therefore, reproducibility must be built into the software architecture rather than added only when preparing the final research report.

### 8.10.2 Dataset reproducibility

For each dataset, record:

- Original filename.
- Source provider.
- Product identifier.
- Platform.
- Collection.
- Acquisition date and time.
- Download or retrieval date.
- File checksum.
- File size.
- Source location or catalogue reference.
- Spatial and temporal coverage.

Original files must remain preserved, and derived datasets should retain references to their raw inputs.

### 8.10.3 Software reproducibility

Record:

| Item | Information to preserve |
| --- | --- |
| Source code | Exact Git commit or release identifier. |
| Python version | Runtime version. |
| Dependencies | Locked package versions. |
| Frontend dependencies | Package-lock information. |
| Database | Schema and migration version. |
| Configuration | Processing parameters. |
| Environment | Required environment variables and service configuration. |
| Randomness | Random seeds and sampling configuration, where applicable. |
| Operating environment | Relevant operating-system or container details. |

Credentials and private API keys must never be placed in the public repository or experiment report.

### 8.10.4 Processing-run reproducibility

Every experiment should generate a processing-run manifest.

Example:

```
{
  "run_id": "experiment_001",
  "method": "footprint_aware_matching",
  "method_version": "1.0.0",
  "study_area_id": "study_area_01",
  "modis_product": "MOD14",
  "modis_collection": "6.1",
  "viirs_product": "VNP14IMG",
  "viirs_collection": "2",
  "distance_threshold_km": 2.0,
  "time_threshold_minutes": 30,
  "geometry_method": "pixel_polygon",
  "quality_policy": "qc_v1",
  "input_manifest": "input_manifest.json",
  "code_commit": "record_exact_git_commit",
  "output_manifest": "output_manifest.json"
}
```

This is a conceptual example. Actual product identifiers, settings, versions, and commit hashes must come from the executed experiment.

### 8.10.5 Deterministic execution

Where possible, identical inputs and configurations should produce identical outputs.

To support this:

- Use deterministic sorting and identifier assignment.
- Fix random seeds for randomized sampling.
- Define handling of missing values.
- Use consistent timestamp conventions.
- Record geometry and projection settings.
- Preserve the exact processing configuration.
- Avoid dependence on undocumented external state.
- Version the algorithms and coefficient files.

Some numerical calculations can differ slightly across software or hardware environments. Such differences should be documented and handled using justified numerical tolerances.

### 8.10.6 Train, tuning, and held-out evaluation data

Even when machine learning is not used, the evaluation data should be separated to avoid tuning and reporting on exactly the same reference cases.

Use three logical groups:

**A. Development data**

Used to build and debug the pipeline.

**B. Tuning data**

Used to select matching thresholds, quality rules, and other method parameters.

**C. Held-out evaluation data**

Used to assess final performance after the methodology has been fixed.

Where possible, divide the data by geographical area, acquisition period, fire event, or granule rather than randomly splitting individual pixels.

This reduces the risk of related observations appearing in both tuning and evaluation groups.

The split must also maintain sufficient representation of important fire and observation conditions.

### 8.10.7 Reproducibility tests

The following tests should be part of the evaluation process:

| Test | Purpose |
| --- | --- |
| Repeated ingestion | Confirm repeated processing does not create unintended duplicates. |
| Hash verification | Confirm original source files remain unchanged. |
| Schema validation | Confirm consistent observation structures. |
| Geometry tests | Confirm valid polygons and correct area calculations. |
| Timestamp tests | Confirm consistent time interpretation. |
| Matching determinism | Confirm identical inputs and settings produce identical candidate relationships. |
| Operator test | Confirm published or reference implementation examples can be reproduced. |
| Sensitivity-run comparison | Confirm every run records its own configuration and results. |
| Database integrity | Confirm links between observations, files, and derived outputs remain valid. |
| End-to-end test | Confirm the full processing pipeline can be executed using a documented dataset. |

### 8.10.8 Publication and archival package

The final project repository should contain:

```
project/
│
├── data/
│   ├── manifests/
│   ├── sample_metadata/
│   └── synthetic_fixtures/
│
├── configs/
│   ├── baseline.yaml
│   ├── footprint_matching.yaml
│   ├── frp_operator.yaml
│   └── evaluation.yaml
│
├── experiments/
│   ├── experiment_001/
│   ├── experiment_002/
│   └── experiment_003/
│
├── reports/
│   ├── matching_evaluation/
│   ├── frp_evaluation/
│   ├── opportunity_evaluation/
│   ├── sensitivity_analysis/
│   └── ablation_study/
│
├── tests/
│
├── docs/
│   ├── methodology.md
│   ├── data_dictionary.md
│   └── reproducibility.md
│
├── requirements.txt
├── README.md
└── LICENSE
```

This is a recommended logical structure. It can be adapted to the existing repository without unnecessarily duplicating files or creating multiple sources of truth.

Large satellite files need not necessarily be committed to GitHub. Instead, publish their metadata manifests, retrieval instructions, checksums, and any legally shareable sample data.

### 8.10.9 Reproducibility checklist

Before publishing an experiment, verify:

- [ ]  Input products and collections are recorded.
- [ ]  Original files are preserved.
- [ ]  File checksums are available.
- [ ]  Source code version is recorded.
- [ ]  Processing configuration is preserved.
- [ ]  All thresholds and assumptions are documented.
- [ ]  Processing warnings are recorded.
- [ ]  Results can be regenerated.
- [ ]  Independent reference data are identified.
- [ ]  Known limitations are disclosed.
- [ ]  Final tables and figures can be generated from stored outputs.

---

## 8.11 Statistical Design and Uncertainty Reporting

### 8.11.1 Sample selection

A strong evaluation should use a representative sample rather than selecting only cases that are easy to match.

The reference sample should represent relevant combinations of:

- Study region.
- Land-cover type.
- Fire size or reference fire characteristics.
- Daytime and nighttime acquisition.
- Near-nadir and off-nadir viewing geometry.
- Cloud and observation-quality conditions.
- Satellite platform.
- Season and acquisition period.

A stratified sampling design can help ensure that important conditions are represented.

The sample size should be selected based on the available reference data, the expected variability, and the precision required for the main evaluation metrics. A small pilot can be used to estimate data availability and variability before fixing the full sample size.

### 8.11.2 Avoiding sample bias

The evaluation must not include only observations where both sensors already detected fire.

Such a sample would exclude important conditions, including:

- Valid non-detections.
- Cloud-obscured cases.
- Small fires detected by only one sensor.
- Uncovered areas.
- Ambiguous candidate relationships.

The selected sample must reflect the scientific question being tested.

### 8.11.3 Confidence intervals

Where suitable, report uncertainty intervals around estimated metrics.

For example, precision and recall can be reported with confidence intervals rather than only single values.

Bootstrap resampling may also be used for statistics such as FRP bias, MAE, and RMSE.

However, observations from the same fire, granule, or time period may be correlated. Resampling individual pixels independently can therefore underestimate uncertainty.

A more defensible strategy is to resample at an appropriate independent grouping level, such as:

- Fire event.
- Granule.
- Acquisition day.
- Geographic block.

The selected resampling unit must match the dependence structure of the data.

### 8.11.4 Statistical comparison between methods

When baseline and proposed methods are evaluated on the same reference cases, compare their metric differences.

For example:

$\Delta F1=F1_{proposed}-F1_{baseline}$

$\Delta MAE=MAE_{proposed}-MAE_{baseline}$

A positive $\Delta F1$ indicates higher F1 for the proposed method.

A negative $\Delta MAE$ indicates lower FRP error.

Where appropriate, uncertainty intervals should be calculated for these differences using paired or clustered resampling.

The goal is to evaluate whether the improvement is meaningful and robust, not merely whether one reported number is larger or smaller.

---

## 8.12 Integrated Experimental Matrix

The following matrix connects the entire methodology with its evaluation procedure.

| ID | Research question | Baseline | Proposed evaluation | Main output |
| --- | --- | --- | --- | --- |
| E0 | Is input processing correct? | Source-file inspection | Ingestion and validation tests | Data-quality report |
| E1 | How do the sensors differ? | Native MODIS and VIIRS statistics | Individual sensor characterization | Distribution and coverage analysis |
| E2 | Can nearby detections be associated? | Distance/time matching | Baseline validation | Candidate performance |
| E3 | Does footprint geometry improve associations? | Centre-based matching | Footprint-aware matching validation | Matching metrics |
| E4 | What is gained by retaining many-to-many relationships? | One-to-one comparison | Candidate-graph evaluation | Ambiguity and association analysis |
| E5 | Does the FRP method improve comparison? | Original FRP | Observation-operator comparison | FRP evaluation |
| E6 | Does observation opportunity explain disagreements? | Unmatched-count analysis | Opportunity-aware evaluation | Opportunity-state accuracy |
| E7 | How does aggregation affect conclusions? | Native observation statistics | Common-grid analysis | Regional activity metrics |
| E8 | Are the results parameter-dependent? | Initial configuration | Sensitivity analysis | Robustness report |
| E9 | Which components contribute? | Full pipeline | Ablation study | Component-contribution analysis |
| E10 | Do results agree with external evidence? | Satellite-only comparison | Independent-reference evaluation | Validation report |
| E11 | Can results be reproduced? | Original processing run | Independent rerun | Reproducibility report |

This matrix should be used as the main experimental tracking document.

---

## 8.13 Expected Evaluation Outputs

The project should generate the following evidence-based deliverables.

| Deliverable | Contents |
| --- | --- |
| Study-area report | Geographic boundaries, period, product selection, and justification. |
| Dataset characterization report | MODIS and VIIRS detection, FRP, quality, and coverage statistics. |
| Baseline matching report | Distance/time candidate results. |
| Footprint matching report | Geometry-based candidate results and comparison metrics. |
| Association validation report | Precision, recall, ambiguity, and reference-supported relationships. |
| FRP evaluation report | Original and operator-processed measurement comparisons. |
| Opportunity evaluation report | Coverage, valid non-detection, cloud, invalid, and unknown states. |
| Sensitivity report | Effects of parameter variations. |
| Ablation report | Contribution of individual methodology components. |
| Independent validation report | Results against suitable external reference evidence. |
| Reproducibility package | Dataset manifests, configurations, software versions, and processing outputs. |

### 8.13.1 Proposed result-reporting table

Use a consistent format when reporting the final experiments.

| Metric | Baseline | Proposed method | Difference | Evidence |
| --- | --- | --- | --- | --- |
| Candidate associations | To calculate | To calculate | To calculate | Matching report |
| Precision | To calculate | To calculate | To calculate | Reference validation |
| Recall | To calculate | To calculate | To calculate | Reference validation |
| F1-score | To calculate | To calculate | To calculate | Reference validation |
| FRP MAE | To calculate | To calculate | To calculate | FRP evaluation |
| FRP bias | To calculate | To calculate | To calculate | FRP evaluation |
| Opportunity-state accuracy | To calculate | To calculate | To calculate | Opportunity validation |
| Valid observed-area agreement | To calculate | To calculate | To calculate | Coverage evaluation |

The table must only be populated with measured experimental results. A missing metric should remain marked as unavailable rather than being estimated.

---

## 8.14 Limitations of the Evaluation Design

Several limitations must be considered when interpreting the final results.

### A. Reference data are not always available

High-resolution thermal or airborne observations may be limited to selected areas and dates.

### B. Temporal coincidence is difficult

A fire can change significantly between satellite overpasses. A high-resolution image acquired at another time may not describe the exact same fire state.

### C. Reference observations have their own uncertainties

ASTER, airborne observations, ground records, Landsat, and Sentinel data have different spatial, temporal, and measurement limitations.

### D. Agreement is not the same as accuracy

Two sensors may agree and still miss the same event or share similar errors.

### E. Detection and FRP accuracy are separate questions

A method that improves detection associations does not automatically improve FRP measurement accuracy.

### F. Study-area results may not generalize globally

Performance in one environment cannot automatically be claimed for every biome, fire regime, or geographical region.

### G. Parameter tuning can influence reported performance

If thresholds are selected and evaluated using exactly the same reference cases, reported performance may be optimistically biased.

### H. Derived grid measurements depend on aggregation assumptions

Grid summaries can change with cell size, alignment, time window, and coverage rules.

All these limitations should accompany the final results and scientific conclusions.

---

## 8.15 Final Evaluation Strategy

The proposed evaluation strategy moves from basic software correctness to independent scientific assessment.

```
          STUDY-AREA SELECTION
                   |
                   v
          DATASET CHARACTERIZATION
                   |
                   v
            BASELINE EXPERIMENTS
                   |
                   v
            MATCHING VALIDATION
                   |
                   v
              FRP EVALUATION
                   |
                   v
       OBSERVATION-OPPORTUNITY EVALUATION
                   |
                   v
             SENSITIVITY ANALYSIS
                   |
                   v
                ABLATION STUDY
                   |
                   v
          INDEPENDENT VALIDATION
                   |
                   v
             REPRODUCIBILITY
                   |
                   v
       EVIDENCE-BASED CONCLUSIONS
```

The final conclusions should answer:

1. Whether footprint-aware matching improves the identification of valid candidate associations.
2. Whether many-to-many association retains useful information.
3. Whether observation operators improve the comparability of the selected FRP datasets.
4. Whether observation-opportunity information improves the interpretation of detection disagreements.
5. Whether common-grid activity analysis produces stable regional summaries.
6. Which methodological components contribute measurable improvements.
7. How reliably the methodology performs across different study conditions.
8. Which results remain uncertain because of insufficient reference evidence.

The project should report both improvements and limitations. A method that identifies where comparisons are not scientifically valid can be as useful as a method that produces more matches.

**The ultimate objective is not to make MODIS and VIIRS produce identical results. It is to demonstrate, using controlled experiments and independent evidence, when their observations can be compared, how their differences arise, and how confidently those differences can be interpreted.**

---

## References

[1] Giglio, L., Schroeder, W., and Justice, C. O. (2016). *The Collection 6 MODIS Active Fire Detection Algorithm and Fire Products.* Remote Sensing of Environment.

[https://doi.org/10.1016/j.rse.2016.02.054](https://doi.org/10.1016/j.rse.2016.02.054)

[2] NASA. (2021). *MODIS Collection 6 and Collection 6.1 Active Fire Product User's Guide.*

[https://www.earthdata.nasa.gov/s3fs-public/2023-09/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf](https://www.earthdata.nasa.gov/s3fs-public/2023-09/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf)

[3] NASA. (2016). *Visible Infrared Imaging Radiometer Suite (VIIRS) 375 m Active Fire Detection and Characterization Algorithm Theoretical Basis Document.*

[https://viirsland.gsfc.nasa.gov/PDF/VIIRS_activefire_375m_ATBD.pdf](https://viirsland.gsfc.nasa.gov/PDF/VIIRS_activefire_375m_ATBD.pdf)

[4] NASA VIIRS Land Products. *VIIRS NASA Fire Product Validation.*

[https://viirsland.gsfc.nasa.gov/Val/Fire_Val.html](https://viirsland.gsfc.nasa.gov/Val/Fire_Val.html)

[5] Csiszar, I. A., Morisette, J. T., and Giglio, L. (2006). *Validation of Active Fire Detection From Moderate-Resolution Satellite Sensors: The MODIS Example in Northern Eurasia.* IEEE Transactions on Geoscience and Remote Sensing, 44(7), 1757–1764.

[https://doi.org/10.1109/TGRS.2006.875941](https://doi.org/10.1109/TGRS.2006.875941)

[6] Stroppiana, D., Franquesa, M., Sali, M., and Gatti, A. (2022). *ESA CCI ECV Fire Disturbance: Product Validation Plan, Version 3.1.*

[https://climate.esa.int/documents/2794/Fire_cci_D2.5_PVP_v3.1.pdf](https://climate.esa.int/documents/2794/Fire_cci_D2.5_PVP_v3.1.pdf)

[7] ESA Climate Change Initiative. *FireCCI51 — MODIS Fire_cci Burned Area Pixel Product, Version 5.1.*

[https://developers.google.com/earth-engine/datasets/catalog/ESA_CCI_FireCCI_5_1](https://developers.google.com/earth-engine/datasets/catalog/ESA_CCI_FireCCI_5_1)

# 9. Project Application

## 9.1 Introduction

The proposed application provides an interactive environment for exploring, comparing, and evaluating MODIS and VIIRS active-fire observations.

The scientific processing modules operate in the backend, while the frontend presents their outputs through maps, charts, calendars, comparison panels, and downloadable reports.

The application is designed around seven major functional areas:

1. User personas and workflows.
2. Unified hotspot explorer.
3. Explainable matching.
4. FRP comparison.
5. Burning-activity calendar.
6. Evidence and uncertainty report.
7. Data export.

These features are connected through a common observation and provenance model.

A user should be able to select a geographical area and time period, explore the available satellite observations, investigate candidate relationships, compare FRP measurements, examine observation opportunities, and export the results without losing their connection to the original source data.

### 9.1.1 Main application objectives

| Objective | Application responsibility |
| --- | --- |
| Unified exploration | Display MODIS and VIIRS observations in one geographical interface. |
| Sensor comparison | Allow users to compare observations from different platforms. |
| Explainability | Show why two observations were or were not associated. |
| Measurement analysis | Compare original and operator-processed FRP values. |
| Opportunity awareness | Distinguish fire detections from valid non-detections and missing observation opportunities. |
| Evidence transparency | Expose the source data, methods, assumptions, and uncertainty behind each result. |
| Data accessibility | Allow selected observations and analysis results to be exported in useful formats. |
| Reproducibility | Preserve the processing configuration and provenance associated with results. |

### 9.1.2 Application design principles

The application should follow these principles:

**A. Show the source of every observation**

A hotspot must be identifiable by its sensor, satellite platform, product, collection, acquisition time, and source record.

**B. Never hide sensor differences**

MODIS and VIIRS should remain distinguishable even when displayed together.

**C. Separate detections from candidate relationships**

A hotspot, a candidate cross-sensor association, and a confirmed physical fire event are different concepts.

**D. Preserve original measurements**

Original FRP and confidence values must remain accessible after any harmonization or transformation.

**E. Explain scientific decisions**

A candidate association should have an explanation containing its matching method, measurements, and thresholds.

**F. Make uncertainty visible**

Missing coverage, cloud-obscured areas, invalid observations, and unknown states should not be disguised as zero fire activity.

**G. Make results reproducible**

Every major analysis result should be linked to its source observations and processing configuration.

---

## 9.2 User Personas and Workflows

### 9.2.1 What is a user persona?

A user persona represents a type of person who may use the application and describes their goals, requirements, and expected interaction with the system.

Different users need different types of information.

A fire researcher may need detailed pixel-footprint geometry and FRP statistics, while a forest or emergency-management analyst may need a quick overview of fire activity and the reliability of the observations.

The application should support these different needs without changing the underlying scientific data.

### 9.2.2 Proposed user personas

#### Persona 1 — Fire and Remote-Sensing Researcher

**Profile:** A researcher studying satellite active-fire products, fire behaviour, and cross-sensor harmonization.

**Main goals:**

- Compare MODIS and VIIRS observations.
- Investigate differences in fire-pixel detection.
- Examine spatial footprints and observation geometry.
- Analyse FRP measurements.
- Evaluate different matching configurations.
- Download data for further scientific analysis.

**Required features:**

- Native observation explorer.
- Pixel-footprint visualization.
- Explainable matching.
- Original and operator-processed FRP comparison.
- Filtering by sensor, product, time, and quality.
- Reproducibility and evidence reports.
- Data export.

**Typical workflow:**

```
Select study area
       |
       v
Choose MODIS and VIIRS products
       |
       v
Select date range
       |
       v
Explore satellite observations
       |
       v
Inspect candidate relationships
       |
       v
Compare FRP measurements
       |
       v
Review uncertainty and evidence
       |
       v
Export results
```

#### Persona 2 — Forest and Fire-Activity Analyst

**Profile:** A user interested in monitoring the geographical and temporal distribution of active-fire observations.

**Main goals:**

- Identify areas with repeated fire detections.
- Examine changes in fire activity over time.
- Compare observations from different satellite platforms.
- Identify periods with insufficient observation coverage.
- View geographical patterns and summaries.

**Required features:**

- Unified hotspot explorer.
- Date and time filters.
- Burning-activity calendar.
- Regional activity summaries.
- Coverage-aware maps.
- Downloadable summaries.

**Typical workflow:**

```
Select geographical region
          |
          v
Choose observation period
          |
          v
View hotspot distribution
          |
          v
Examine daily activity calendar
          |
          v
Check sensor coverage
          |
          v
Compare MODIS and VIIRS
          |
          v
Export regional summary
```

#### Persona 3 — Data Scientist and Geospatial Analyst

**Profile:** A technical user who wants to investigate the underlying observations and derived results.

**Main goals:**

- Examine observation records.
- Investigate data-quality issues.
- Analyse spatial relationships.
- Compare matching configurations.
- Reproduce statistical results.
- Integrate exported data with Python, GIS, or other analytical tools.

**Required features:**

- Observation-level data table.
- Detailed metadata.
- Candidate-association graph.
- Matching metrics.
- FRP comparison statistics.
- CSV, GeoJSON, GeoPackage, and other suitable exports.
- Processing-run metadata.

**Typical workflow:**

```
Select dataset
      |
      v
Inspect observation records
      |
      v
Filter by QC and geometry
      |
      v
Run or inspect matching results
      |
      v
Analyse metrics
      |
      v
Review processing configuration
      |
      v
Export analytical dataset
```

#### Persona 4 — Disaster-Management or Operational Analyst

**Profile:** A user who needs to examine available satellite fire observations to support situational awareness.

**Main goals:**

- Explore currently available fire observations.
- Identify regions with clusters of detected hotspots.
- Understand whether a region was observed adequately.
- View differences between satellite observations.
- Obtain a shareable evidence summary.

**Required features:**

- Geographical overview.
- Clear sensor identification.
- Time filtering.
- Coverage and quality information.
- Candidate-association explanations.
- Exportable summaries.

**Typical workflow:**

```
Open study region
       |
       v
View available fire observations
       |
       v
Inspect recent observation periods
       |
       v
Compare satellite detections
       |
       v
Check observation limitations
       |
       v
Generate summary
```

The application should be presented as a satellite-data analysis and decision-support tool. It should not be presented as a replacement for official emergency alerts, verified fire reports, or operational command systems.

#### Persona 5 — Research Evaluator or Project Reviewer

**Profile:** A reviewer who needs to understand the scientific contribution, methodology, and reliability of the application.

**Main goals:**

- Understand the difference between MODIS and VIIRS observations.
- See how candidate matching works.
- Inspect how FRP measurements are compared.
- Understand the treatment of missing observations.
- Review evidence and uncertainty.
- Check whether the processing is reproducible.

**Required features:**

- Methodology overview.
- Explainable matching.
- FRP comparison.
- Evidence report.
- Validation results.
- Reproducibility information.

**Typical workflow:**

```
Open project overview
        |
        v
Select example study region
        |
        v
Explore MODIS and VIIRS data
        |
        v
Inspect an explained candidate match
        |
        v
Review FRP comparison
        |
        v
Inspect evidence and uncertainty
        |
        v
Download evaluation report
```

### 9.2.3 Persona-to-feature mapping

| Application feature | Researcher | Fire analyst | Data scientist | Operational analyst | Reviewer |
| --- | --- | --- | --- | --- | --- |
| Hotspot explorer | High | High | High | High | High |
| Explainable matching | High | Medium | High | Medium | High |
| FRP comparison | High | Medium | High | Medium | High |
| Activity calendar | Medium | High | Medium | High | Medium |
| Evidence report | High | High | High | High | High |
| Data export | High | Medium | High | Medium | High |
| Processing configuration | High | Medium | High | Low | High |

This mapping helps determine which application features deserve the highest priority.

---

## 9.3 Overall Application Navigation

### 9.3.1 Proposed application layout

The interface should provide a consistent navigation structure across all its major analytical features.

A proposed navigation menu is:

```
+---------------------------------------------------------+
| PROJECT APPLICATION                  User / Settings    |
+---------------------------------------------------------+
|                                                         |
|  Dashboard                                              |
|                                                         |
|  1. Hotspot Explorer                                    |
|                                                         |
|  2. Explainable Matching                                |
|                                                         |
|  3. FRP Comparison                                      |
|                                                         |
|  4. Burning-Activity Calendar                           |
|                                                         |
|  5. Evidence & Uncertainty                              |
|                                                         |
|  6. Data Export                                         |
|                                                         |
|  7. Data & Processing Information                       |
|                                                         |
+---------------------------------------------------------+
```

The dashboard acts as the entry point. It should summarize the available dataset and provide direct access to the detailed analytical modules.

### 9.3.2 Dashboard overview

The dashboard may display:

| Dashboard element | Description |
| --- | --- |
| Selected study area | Geographical region currently being analysed. |
| Selected period | Start and end dates. |
| MODIS observations | Number of available MODIS observation records. |
| VIIRS observations | Number of available VIIRS observation records. |
| Candidate associations | Number of stored cross-sensor candidate relationships. |
| Unmatched observations | Number of eligible observations without a qualifying candidate. |
| Observation coverage | Available valid-area and coverage statistics. |
| FRP summary | Selected FRP statistics, with units. |
| Recent processing runs | Previously executed or imported analyses. |
| Data quality status | Summary of data availability and processing warnings. |

Every summary must be calculated using the selected filters and clearly state its underlying observation unit.

For example, the number of fire-pixel observations must not be labelled as the number of physical fires.

---

## 9.4 Unified Hotspot Explorer

### 9.4.1 Purpose

The Unified Hotspot Explorer is the main geographical interface of the application.

Its objective is to allow users to view MODIS and VIIRS active-fire observations within one map while retaining the original identity and characteristics of each sensor.

The user should be able to explore where observations occurred, when they were acquired, how they relate spatially, and what source information is available for each record.

### 9.4.2 Main explorer layout

A proposed layout is:

```
+--------------------------------------------------------------+
|                    UNIFIED HOTSPOT EXPLORER                  |
+--------------------------------------------------------------+
| Study Area | Date Range | Sensor | Platform | Search         |
+-------------------------------+------------------------------+
|                               |                              |
|                               |       OBSERVATION PANEL      |
|                               |                              |
|                               |  Selected Observation        |
|                               |  Sensor: VIIRS               |
|                               |  Platform: NOAA-20           |
|                               |  Product: VJ114IMG           |
|                               |  Acquisition Time: ...       |
|           MAP                 |  FRP: ... MW                 |
|                               |  Quality: ...                |
|   MODIS and VIIRS layers      |                              |
|                               |  View Details                |
|   Footprints and coverage     |  View Matching Results      |
|                               |                              |
+-------------------------------+------------------------------+
| Layers | Legend | Time Slider | Observation Summary          |
+--------------------------------------------------------------+
```

### 9.4.3 Map layers

The explorer should support several optional map layers.

| Layer | Purpose |
| --- | --- |
| MODIS detections | Display MOD14 and MYD14 fire observations. |
| VIIRS detections | Display VNP14IMG, VJ114IMG, and VJ214IMG observations. |
| Footprint geometry | Display the spatial area represented by a pixel when reliable geometry is available. |
| Candidate relationships | Display selected cross-sensor candidate associations. |
| Observation coverage | Show the available coverage geometry. |
| Cloud and quality states | Display selected source quality or observation-opportunity information. |
| Common-grid results | Show aggregated activity information. |
| Reference data | Display suitable independent validation layers where available. |

Each layer should be independently switchable.

A user must be able to display only MODIS, only VIIRS, or both simultaneously.

### 9.4.4 Sensor identification

MODIS and VIIRS observations must remain visually distinguishable.

The application should identify each record using clear sensor and platform labels.

For example:

| Observation | Sensor | Platform | Product |
| --- | --- | --- | --- |
| Record A | MODIS | Terra | MOD14 |
| Record B | MODIS | Aqua | MYD14 |
| Record C | VIIRS | Suomi-NPP | VNP14IMG |
| Record D | VIIRS | NOAA-20 | VJ114IMG |
| Record E | VIIRS | NOAA-21 | VJ214IMG |

The legend should explain the visual representation.

Colour or shape should not be the only means of identifying a sensor. Text labels and accessible legends should also be available.

### 9.4.5 Observation filters

The explorer should allow users to filter observations using:

**Geographical filters**

- Country or region.
- Study-area boundary.
- Latitude and longitude range.
- User-defined geographical selection, where supported.

**Temporal filters**

- Start date.
- End date.
- Specific acquisition date.
- Time interval.
- Day or night classification, where available.

**Sensor filters**

- MODIS.
- VIIRS.
- Individual satellite platform.
- Product identifier.
- Product collection.

**Measurement filters**

- FRP range.
- Native confidence values or categories.
- Available brightness-temperature values.

**Quality filters**

- Quality-control status.
- Source QA conditions.
- Observation-opportunity state.
- Availability of footprint geometry.

**Relationship filters**

- Unmatched observations.
- Single candidates.
- Multiple candidates.
- Strong candidates.
- Ambiguous groups.

The user must be able to clear or reset filters easily.

### 9.4.6 Observation information panel

When the user selects a hotspot, the application should display an observation information panel.

Suggested content:

| Field | Example description |
| --- | --- |
| Observation ID | Unique internal identifier. |
| Sensor | MODIS or VIIRS. |
| Platform | Specific satellite. |
| Product | Original product identifier. |
| Collection | Product collection. |
| Acquisition time | Timestamp in UTC. |
| Latitude | Observation location. |
| Longitude | Observation location. |
| FRP | Original value and unit, where available. |
| Confidence | Original value or category and its source scheme. |
| Quality | Source and derived quality information. |
| Footprint | Availability and geometry details. |
| Raw asset | Reference to the original file. |
| Matching status | Stored relationship information, if any. |

Selecting an observation should also allow the user to open its original source and processing history where these are available.

### 9.4.7 Time-based exploration

A time slider can be used to explore observations across the selected period.

The interface should support:

- Moving between observation times.
- Selecting a date or interval.
- Displaying observations acquired within the selected time window.
- Comparing MODIS and VIIRS acquisition times.
- Showing the time difference for related observations.

The default time interval must be displayed explicitly. The user should not have to guess whether the map represents one overpass, a day, or an entire month.

### 9.4.8 Clustering and display performance

When many observations are located close together, showing every point at once can make the map difficult to understand.

The application can use visual clustering or density-based display at smaller map scales.

However:

- A visual cluster must not be treated as a confirmed physical fire event.
- Expanding a visual cluster should reveal its underlying observation records.
- The underlying source observations must remain individually accessible.
- Cluster counts must state whether they represent observations, candidate associations, or estimated events.

Visual clustering is a display technique. Scientific event inference remains a separate analytical process.

### 9.4.9 Explorer outputs

The Unified Hotspot Explorer should support:

- Observation selection.
- Side-by-side sensor inspection.
- Map screenshots or saved views.
- Selected observation export.
- Candidate relationship inspection.
- Access to detailed FRP and evidence information.

---

## 9.5 Explainable Matching

### 9.5.1 Purpose

Explainable Matching allows users to understand why two MODIS and VIIRS observations were identified as possible counterparts.

The application must not present a matching result as an unexplained label such as "Matched: Yes."

Instead, users should be able to inspect the spatial, temporal, and geometrical evidence behind each candidate relationship.

### 9.5.2 Matching overview

The interface should show the three distinct concepts:

1. Original satellite observations.
2. Candidate cross-sensor associations.
3. Independently estimated physical fire events, if an event-inference module is implemented.

The initial application should primarily focus on the first two.

### 9.5.3 Candidate matching interface

```
+---------------------------------------------------------+
|                 EXPLAINABLE MATCHING                    |
+---------------------------------------------------------+
| Selected MODIS Observation       Selected VIIRS          |
|                                                         |
| Platform: Terra                  Platform: NOAA-20       |
| Product: MOD14                   Product: VJ114IMG       |
| Acquisition: ...                 Acquisition: ...       |
| FRP: ... MW                      FRP: ... MW             |
+---------------------------------------------------------+
|                 SPATIAL COMPARISON                      |
|                                                         |
|     MODIS footprint + VIIRS footprint                   |
|                                                         |
+---------------------------------------------------------+
| MATCHING EVIDENCE                                       |
|                                                         |
| Centre Distance:                 ... km                 |
| Time Difference:                 ... minutes            |
| Intersection Area:               ... km²                |
| IoU:                              ...                    |
| Smaller-footprint Overlap:        ...                    |
| Boundary Distance:                ... km                |
|                                                         |
| Applied Method: Footprint-aware matching                |
| Applied Configuration: ...                              |
| Relationship Status: ...                                |
+---------------------------------------------------------+
| Other Candidate Relationships                           |
+---------------------------------------------------------+
```

### 9.5.4 Matching evidence

For each candidate relationship, display:

| Evidence | Description |
| --- | --- |
| Centre distance | Distance between observation centres. |
| Acquisition-time difference | Difference between the two acquisition times. |
| Intersection area | Geographical area shared by the two footprints. |
| IoU | Intersection relative to their combined area. |
| Smaller-footprint overlap | Fraction of the smaller footprint covered by the intersection. |
| Boundary distance | Distance between footprint boundaries. |
| Geolocation availability | Indicates whether geometry is derived from original geolocation data or a fallback. |
| Quality information | Relevant source and QC conditions. |
| Opportunity information | Whether both areas had meaningful observation opportunities. |

Values that cannot be calculated should be shown as unavailable, not as zero.

### 9.5.5 Explainable decision panel

The application should provide a plain-language explanation.

For example:

**Illustrative explanation**

> These observations were retained as a candidate association because their acquisition times differed by less than the configured temporal limit and their pixel footprints overlapped. The smaller VIIRS footprint was largely contained within the MODIS footprint. This supports a spatial-temporal relationship, but does not independently confirm that both observations represent the same physical fire.
> 

The application should generate this explanation from actual calculated values and rules rather than using a fixed sentence for every candidate.

### 9.5.6 Relationship statuses

Proposed display statuses include:

| Status | Meaning |
| --- | --- |
| Unmatched | No qualifying candidate was found. |
| Single candidate | One qualifying candidate relationship exists. |
| Multiple candidates | Several qualifying relationships exist. |
| Strong candidate | Relationship meets the configured strong-candidate criteria. |
| Ambiguous group | Multiple connected observations require further interpretation. |
| Rejected | The relationship failed the selected criteria. |

These statuses describe the candidate relationship structure. They do not represent a calibrated probability of physical fire identity.

### 9.5.7 Many-to-many relationship visualization

A relationship graph can show how observations are connected.

For example:

```
       MODIS                    VIIRS

         M1 -------------------- V1
          \                       /
           \                     /
            \------------------ V2

         M2 -------------------- V3
          \                     /
           \------------------ V2
```

Users should be able to select an observation and view all of its qualifying candidates.

This is important because a single satellite observation may overlap multiple observations from the other sensor.

### 9.5.8 Baseline-versus-footprint comparison

The interface should allow users to compare the results of different matching methods.

| Comparison | Baseline | Footprint-aware |
| --- | --- | --- |
| Spatial representation | Observation centre | Pixel footprint geometry |
| Spatial metric | Haversine distance | Overlap and distance metrics |
| Temporal metric | Acquisition-time difference | Acquisition-time difference |
| Many-to-many relationships | Supported by candidate logic | Supported by candidate graph |
| Geometry evidence | Not required | Required for full footprint matching |
| Main limitation | Ignores actual footprint shape | Depends on footprint availability and quality |

When a candidate exists under one method but not the other, the application should explain the reason.

---

## 9.6 FRP Comparison

### 9.6.1 Purpose

The FRP Comparison module allows users to examine how MODIS and VIIRS Fire Radiative Power measurements differ.

It should display both original sensor measurements and any derived measurements produced by an implemented observation-operator method.

The purpose is to investigate sensor-dependent measurement differences, not simply to make the two measurements look similar.

### 9.6.2 Main comparison modes

**A. Observation-level comparison**

Displays the original MODIS and VIIRS FRP values for selected candidate relationships.

**B. Footprint-aware comparison**

Allows users to inspect FRP differences alongside pixel footprint size and overlap.

**C. Observation-operator comparison**

Displays the effect of the selected sensor-specific observation operators.

**D. Common-grid comparison**

Displays FRP summaries over the same geographical cells and defined observation intervals.

### 9.6.3 Proposed FRP interface

```
+---------------------------------------------------------+
|                    FRP COMPARISON                       |
+---------------------------------------------------------+
| Study Area | Date Range | Sensor | Platform             |
+---------------------------------------------------------+
|                                                         |
| MODIS FRP                  VIIRS FRP                     |
|                                                         |
| Mean: ... MW               Mean: ... MW                 |
| Median: ... MW             Median: ... MW               |
| Sample Count: ...          Sample Count: ...            |
|                                                         |
+---------------------------------------------------------+
|                 FRP SCATTER PLOT                        |
|                                                         |
|             VIIRS FRP                                    |
|                  ^                                      |
|                  |       .                              |
|                  |    .     .                           |
|                  | .                                    |
|                  +----------------------> MODIS FRP     |
|                                                         |
|                 1:1 REFERENCE LINE                      |
+---------------------------------------------------------+
| ORIGINAL / OPERATOR-PROCESSED COMPARISON                |
|                                                         |
| Bias | MAE | RMSE | Correlation | Sample Count          |
+---------------------------------------------------------+
| Applied Operator | Product | Version | Configuration   |
+---------------------------------------------------------+
```

### 9.6.4 Visualizations

The module should offer several complementary visualizations.

| Visualization | Purpose |
| --- | --- |
| Scatter plot | Compare paired MODIS and VIIRS FRP values. |
| 1:1 reference line | Show where equal measurements would lie. |
| Histogram | Compare the distribution of FRP values. |
| Box plot | Compare measurement distributions by sensor or platform. |
| Time-series chart | Examine changes in observed FRP over time. |
| Difference plot | Display the difference between paired measurements. |
| Common-grid map | Display aggregated FRP patterns. |
| Error summary | Show bias, MAE, RMSE, and sample count. |

Each visualization should indicate whether it shows original or operator-processed measurements.

### 9.6.5 Original versus adjusted values

Original and derived FRP values should be displayed separately.

| Measurement | Description |
| --- | --- |
| Original MODIS FRP | Value from the source product. |
| Original VIIRS FRP | Value from the source product. |
| MODIS operator result | Derived value using the selected MODIS observation operator. |
| VIIRS operator result | Derived value using the selected VIIRS observation operator. |
| Cross-sensor comparison | Comparison in the selected observation space. |

The application must retain the method, coefficients, input data, and processing version used to calculate derived measurements.

A derived value should never silently replace the original value.

### 9.6.6 FRP warning and interpretation panel

The application should explain:

- FRP is instantaneous radiative power, not total fire energy.
- Different sensors have different detection characteristics.
- Acquisition times may differ.
- Original FRP values are not automatically interchangeable.
- Operator outputs depend on their documented assumptions.
- A harmonized comparison does not guarantee perfect physical measurement accuracy.

This helps prevent users from interpreting the chart as a direct proof that one sensor is correct and the other is incorrect.

---

## 9.7 Burning-Activity Calendar

### 9.7.1 Purpose

The Burning-Activity Calendar presents active-fire observations over time in a calendar-based interface.

It helps users investigate when fire observations occurred, how the observed activity changed, and whether the relevant areas were adequately observed.

Unlike a conventional calendar that simply marks a day as active or inactive, this module must include observation-opportunity information.

### 9.7.2 Calendar views

The application should support:

- Daily view.
- Weekly view.
- Monthly view.
- Seasonal view.
- Yearly overview.

Users should be able to filter the calendar by sensor, platform, study area, and observation period.

### 9.7.3 Calendar information

Each calendar cell should display a meaningful summary.

| Field | Description |
| --- | --- |
| Date | Calendar date. |
| MODIS detection count | Number of selected MODIS fire observations. |
| VIIRS detection count | Number of selected VIIRS fire observations. |
| Candidate count | Number of qualifying cross-sensor candidate relationships. |
| Valid opportunity | Number or fraction of valid observation opportunities. |
| Cloud-obscured fraction | Fraction affected by cloud-related conditions, where available. |
| FRP summary | Selected FRP statistic for the defined interval. |
| Activity status | Derived status based on the available evidence. |

The interface should make the units and counting rules clear.

A count of fire-pixel observations must not be interpreted as a count of separate physical fires.

### 9.7.4 Opportunity-aware calendar states

The following states should be visually distinguishable:

| State | Display interpretation |
| --- | --- |
| Fire detected | One or more valid active-fire detections. |
| Valid no-detection | The area was observed but no fire was classified. |
| Cloud-obscured | Cloud or related conditions limited the observation. |
| Not covered | No relevant satellite coverage was available. |
| Invalid quality | The acquired observation was unsuitable for the selected analysis. |
| Unknown | Information was insufficient to establish opportunity. |

A day with no detections should never automatically be labelled as a day with no fire activity.

### 9.7.5 Example calendar layout

```
+-----------------------------------------------------+
|             NOVEMBER 2026 — ACTIVITY CALENDAR       |
+-----------------------------------------------------+
| MON    TUE    WED    THU    FRI    SAT    SUN       |
+-----------------------------------------------------+
|  1      2      3      4      5      6      7        |
|        ...    ...    ...    ...    ...    ...       |
|                                                     |
|  8      9     10     11     12     13     14        |
|        ...    ...    ...    ...    ...    ...       |
|                                                     |
| 15     16     17     18     19     20     21        |
| ...    ...    ...    ...    ...    ...    ...      |
|                                                     |
| 22     23     24     25     26     27     28        |
| ...    ...    ...    ...    ...    ...    ...      |
|                                                     |
| 29     30                                          |
+-----------------------------------------------------+
| LEGEND                                              |
| Fire detected | Valid no detection | Cloud-obscured |
| Not covered | Invalid quality | Unknown            |
+-----------------------------------------------------+
```

The example illustrates the calendar structure; actual status values must be generated from the observation data.

### 9.7.6 Sensor comparison

The calendar should support:

**Combined view:** Displays the selected activity and opportunity summary for both sensors.

**MODIS-only view:** Displays MODIS activity and opportunity.

**VIIRS-only view:** Displays VIIRS activity and opportunity.

**Side-by-side comparison:** Displays the two sensors in separate calendar panels.

This allows users to identify differences in coverage and acquisition frequency.

### 9.7.7 Seasonal and temporal analysis

The calendar should make it possible to generate:

- Monthly detection summaries.
- Seasonal fire-observation patterns.
- Day/night comparisons.
- Sensor-specific observation counts.
- FRP trends.
- Coverage-adjusted activity summaries.

These summaries must clearly describe the period and observation units used.

---

## 9.8 Evidence and Uncertainty Report

### 9.8.1 Purpose

The Evidence and Uncertainty Report provides a transparent explanation of how a scientific result was produced and what limitations affect its interpretation.

It should allow a reviewer or researcher to move from a final result back to the original satellite observations and processing methods.

The report is especially important because a cross-sensor candidate association is not necessarily a confirmed fire event, and an operator-processed FRP value is not necessarily an independently verified measurement.

### 9.8.2 Main sections of the report

The proposed report should contain the following sections:

**A. Analysis overview**

- Study area.
- Date range.
- Sensors and platforms.
- Product identifiers.
- Product collections.
- Number of input observations.
- Number of valid observations.

**B. Source-data evidence**

- Original source filenames.
- Raw asset identifiers.
- Product metadata.
- File checksums.
- Acquisition timestamps.
- Source references.

**C. Matching evidence**

- Matching method.
- Spatial metrics.
- Temporal difference.
- Applied thresholds.
- Footprint information.
- Competing candidates.
- Relationship status.

**D. FRP evidence**

- Original MODIS FRP.
- Original VIIRS FRP.
- Operator configuration, if applied.
- Derived values.
- Comparison statistics.
- Applicable assumptions.

**E. Observation-opportunity evidence**

- Coverage state.
- Valid observation state.
- Cloud-related information.
- Invalid quality flags.
- Unknown conditions.

**F. Uncertainty and limitations**

- Geolocation uncertainty.
- Temporal mismatch.
- Footprint reconstruction limitations.
- Detection limitations.
- Product QA concerns.
- Grid-resolution effects.
- Missing reference information.

**G. Validation evidence**

- Independent reference data used.
- Reference acquisition time.
- Reference spatial resolution.
- Validation metrics.
- Limitations of the reference data.

**H. Reproducibility information**

- Processing run ID.
- Software version.
- Method version.
- Configuration.
- Source-code commit.
- Output references.

### 9.8.3 Example evidence report

```
+------------------------------------------------------+
|           EVIDENCE AND UNCERTAINTY REPORT            |
+------------------------------------------------------+
| Analysis ID: analysis_001                            |
| Study Area: Selected study region                    |
| Period: Selected date range                          |
| Sensors: MODIS + VIIRS                               |
+------------------------------------------------------+
| SOURCE DATA                                          |
| MODIS Product: MOD14                                 |
| VIIRS Product: VJ114IMG                              |
| Raw Assets: ...                                      |
+------------------------------------------------------+
| MATCHING EVIDENCE                                    |
| Method: Footprint-aware                              |
| Centre Distance: ... km                              |
| Time Difference: ... minutes                         |
| IoU: ...                                             |
| Relationship: Candidate                              |
+------------------------------------------------------+
| FRP COMPARISON                                       |
| Original MODIS FRP: ... MW                           |
| Original VIIRS FRP: ... MW                           |
| Operator Applied: ...                                |
+------------------------------------------------------+
| OBSERVATION OPPORTUNITY                              |
| MODIS: ...                                           |
| VIIRS: ...                                           |
+------------------------------------------------------+
| UNCERTAINTY                                          |
| Geometry: ...                                        |
| Timing: ...                                          |
| Quality: ...                                         |
| Reference limitations: ...                           |
+------------------------------------------------------+
| REPRODUCIBILITY                                      |
| Run ID: ...                                          |
| Method Version: ...                                  |
| Configuration: ...                                   |
+------------------------------------------------------+
```

This is an illustrative report layout. All actual values and statuses must come from stored processing results.

### 9.8.4 Evidence categories

The application should distinguish the origin of its information.

| Evidence category | Meaning |
| --- | --- |
| Direct source observation | Value supplied by the original satellite product. |
| Source-QA-supported | Interpretation based on the source product's quality information. |
| Geometry-derived | Calculated using pixel footprint or geolocation data. |
| Candidate association | Relationship derived from matching rules. |
| Model-adjusted | Result produced by a documented observation operator. |
| Independently validated | Evaluated using suitable independent reference evidence. |
| Insufficient evidence | Information does not support a reliable conclusion. |

These categories should appear next to relevant results.

They should not be combined into an arbitrary universal confidence score.

### 9.8.5 Uncertainty visualization

The application can present uncertainty through:

- Warning labels.
- Missing-data indicators.
- Coverage maps.
- Geometry-quality indicators.
- Acquisition-time differences.
- Confidence intervals where calculated.
- Sensitivity-analysis charts.
- Reference-data availability status.

Uncertainty should be described by its source.

For example, "footprint geometry unavailable" is more informative than a generic label such as "low confidence."

### 9.8.6 Explainable result summary

Each candidate relationship or derived measurement should have a concise interpretation.

For example:

> The selected MODIS and VIIRS observations satisfy the configured spatial and temporal candidate criteria. Their footprints partially overlap, and the acquisition-time difference is within the selected limit. The relationship is retained as a candidate rather than a confirmed physical fire match. The FRP comparison uses the original source measurements and the selected sensor-specific processing configuration.
> 

The application should generate this explanation using the actual stored result.

### 9.8.7 Report formats

The evidence report should support:

- HTML view within the application.
- PDF summary for presentation or sharing.
- JSON evidence record for machine-readable inspection.

The PDF should include the main findings, supporting figures, and limitations. The JSON should preserve more detailed metadata and processing information.

---

## 9.9 Data Export

### 9.9.1 Purpose

Data export allows users to retrieve the observations, candidate associations, measurements, and analysis results generated by the application.

The exported data should remain suitable for further analysis using Python, GIS software, spreadsheets, or other scientific tools.

Export must preserve the relationship between derived information and the original satellite observations.

### 9.9.2 Export categories

The application should support the following export categories.

**A. Observation export**

Contains selected MODIS and VIIRS observation records.

Possible fields:

- Observation ID.
- Sensor.
- Platform.
- Product.
- Collection.
- Latitude.
- Longitude.
- Acquisition time.
- Original FRP.
- Original confidence representation.
- QA information.
- Footprint reference.
- Raw asset reference.

**B. Candidate-association export**

Contains the cross-sensor candidate relationships.

Possible fields:

- Candidate ID.
- MODIS observation ID.
- VIIRS observation ID.
- Matching method.
- Distance.
- Time difference.
- Intersection area.
- IoU.
- Smaller-footprint overlap.
- Candidate status.
- Configuration.
- Processing run ID.

**C. FRP export**

Contains original and derived measurements.

Possible fields:

- Observation ID.
- Sensor and platform.
- Original FRP.
- FRP unit.
- Derived FRP.
- Operator name.
- Operator version.
- Applicable configuration.
- Uncertainty information.
- Processing run ID.

**D. Opportunity export**

Contains observation-opportunity information.

Possible fields:

- Study-area or grid-cell ID.
- Sensor.
- Acquisition interval.
- Coverage state.
- Valid-area fraction.
- Cloud-related information.
- Quality status.
- Opportunity state.

**E. Common-grid export**

Contains aggregated activity data.

Possible fields:

- Grid-cell ID.
- Grid geometry.
- Time interval.
- MODIS detection count.
- VIIRS detection count.
- FRP summaries.
- Valid-area fraction.
- Opportunity state.
- Aggregation method.

**F. Evidence and report export**

Contains the provenance and evaluation information associated with a result.

### 9.9.3 Supported export formats

| Format | Main use | Recommended content |
| --- | --- | --- |
| CSV | Spreadsheet and tabular analysis | Observations, candidate relationships, statistics. |
| JSON | Machine-readable records and metadata | Evidence, configurations, detailed results. |
| GeoJSON | Geographical data exchange | Observation points and supported footprint geometries. |
| GeoPackage | GIS analysis | Large geographical datasets, polygons, and grid layers. |
| Parquet | Efficient analytical workflows | Large observation and analytical tables. |
| PDF | Presentation and documentation | Evidence and uncertainty reports. |
| XLSX | Spreadsheet-based analysis | Summary tables and selected statistical results. |

The application should not force every result into one format.

For example, a detailed footprint dataset is better represented using a suitable geospatial format than a basic CSV file.

### 9.9.4 Export options

Before exporting, users should be able to select:

- Study area.
- Date range.
- Sensor and platform.
- Product and collection.
- Observation quality.
- Matching status.
- FRP range.
- Selected grid resolution.
- Output data category.
- Output format.

The system should clearly state which filters have been applied.

### 9.9.5 Export metadata and provenance

Every export should include a metadata record.

A conceptual export manifest:

```
{
  "export_id": "export_001",
  "created_at": "2026-11-12T00:00:00Z",
  "dataset_type": "candidate_associations",
  "format": "CSV",
  "study_area_id": "study_area_01",
  "filters": {
    "sensor": ["MODIS", "VIIRS"],
    "date_range": {
      "start": "2026-01-01",
      "end": "2026-01-31"
    }
  },
  "matching_method": "footprint_aware",
  "processing_run_id": "run_001",
  "schema_version": "1.0"
}
```

This example describes the proposed export structure. Actual timestamps, filters, and identifiers must be generated from the executed export.

### 9.9.6 Export integrity

The export module should validate:

- Correct data types.
- Consistent timestamp representation.
- Explicit units.
- Coordinate reference system.
- Missing-value handling.
- Geometry validity.
- Schema version.
- Source observation references.
- Processing-run references.

For example, FRP values must include their units. A number without its unit is not sufficient for scientific reuse.

### 9.9.7 Data licensing and redistribution

The application should distinguish between:

- Original source data.
- Derived project data.
- Independently supplied reference information.
- Project-generated reports.

Applicable source-data terms and attribution requirements should be respected when users download or redistribute information.

The application should not imply that every source dataset has identical redistribution rights.

---

## 9.10 Application Architecture

### 9.10.1 Frontend architecture

The frontend is responsible for displaying information and accepting user interactions.

The application currently uses a React, Vite, and TypeScript frontend.

Its logical components can be organized as follows:

```
                  FRONTEND
                     |
          +----------+----------+
          |          |          |
          v          v          v
       Dashboard   Explorer   Analysis
                     |          |
                     |    +-----+-----+
                     |    |     |     |
                     v    v     v     v
                   Map  Matching FRP Calendar
                     |
                     v
                Evidence and Export
```

Suggested frontend modules:

| Module | Responsibility |
| --- | --- |
| Dashboard | Overview and navigation. |
| Hotspot Explorer | Map, layers, filters, and observation panel. |
| Matching View | Candidate relationships and geometric evidence. |
| FRP View | Measurement comparison and statistical charts. |
| Calendar View | Time-based fire activity and observation opportunity. |
| Evidence View | Provenance, uncertainty, and validation information. |
| Export View | Download configuration and export controls. |

### 9.10.2 Backend architecture

The backend currently uses FastAPI and Python.

It should remain responsible for authoritative scientific processing.

Suggested backend services:

| Service | Responsibility |
| --- | --- |
| Observation service | Retrieve and filter observation records. |
| Ingestion service | Manage source data import. |
| Quality service | Provide validation and quality information. |
| Opportunity service | Retrieve and analyse opportunity states. |
| Matching service | Generate and retrieve candidate relationships. |
| Measurement service | Retrieve original and derived FRP results. |
| Aggregation service | Generate common-grid summaries. |
| Evidence service | Compile provenance and uncertainty information. |
| Export service | Generate requested files and metadata manifests. |

### 9.10.3 Conceptual application architecture

```
                 USER INTERFACE
                       |
                       v
              REACT + VITE FRONTEND
                       |
                       v
                  FASTAPI
                 BACKEND API
                       |
       +---------------+----------------+
       |               |                |
       v               v                v
   DATA SERVICES   SCIENCE SERVICES   EXPORT SERVICES
       |               |                |
       |          +----+----+           |
       |          |         |           |
       |          v         v           |
       |       Matching   FRP Analysis  |
       |          |         |           |
       |          +----+----+           |
       |               |                |
       +---------------+----------------+
                       |
                       v
                PERSISTENCE LAYER
                       |
                +------+------+
                |             |
                v             v
          SQLite / DB    Raw File Storage
```

The backend should return both result values and their relevant metadata.

The frontend should not independently recreate scientific calculations that already belong to the backend.

### 9.10.4 Suggested API groups

The following routes illustrate a possible API organization. They are design proposals, not a statement that all these endpoints currently exist.

| API group | Example purpose |
| --- | --- |
| `/api/v1/observations` | Retrieve and filter observations. |
| `/api/v1/study-areas` | Retrieve study-area definitions. |
| `/api/v1/ingestion-runs` | View ingestion records and outcomes. |
| `/api/v1/quality-results` | Retrieve quality-control information. |
| `/api/v1/opportunities` | Query observation-opportunity information. |
| `/api/v1/matching-runs` | Retrieve matching runs and configurations. |
| `/api/v1/candidate-associations` | Retrieve candidate relationships. |
| `/api/v1/measurement-results` | Retrieve original and derived measurement results. |
| `/api/v1/aggregations` | Retrieve common-grid results. |
| `/api/v1/evidence-reports` | Generate or retrieve evidence reports. |
| `/api/v1/exports` | Create and retrieve exports. |

Every analytical API should support appropriate identifiers and filters so that users can trace the result back to its source observations and processing run.

---

## 9.11 User Workflow — Complete Application Journey

The application should allow users to progress from raw satellite information to a documented scientific result.

### 9.11.1 End-to-end workflow

**Step 1 — Select the study area**

The user selects an existing geographical region or defines a new one.

**Step 2 — Select the dataset**

The user chooses the available MODIS and VIIRS products, platforms, collections, and observation period.

**Step 3 — Open the Unified Hotspot Explorer**

The application displays the available observations on a common map.

**Step 4 — Inspect observations**

The user selects individual MODIS or VIIRS observations and examines their source metadata, quality, and FRP values.

**Step 5 — Investigate candidate relationships**

The user opens Explainable Matching and examines centre distance, acquisition-time difference, footprint overlap, and competing candidates.

**Step 6 — Compare measurements**

The user opens the FRP module to compare original measurements and available operator-processed results.

**Step 7 — Examine activity through time**

The user opens the Burning-Activity Calendar to inspect fire observations alongside the observation-opportunity states.

**Step 8 — Review evidence and uncertainty**

The user opens the Evidence and Uncertainty Report to inspect provenance, methods, limitations, and validation information.

**Step 9 — Export results**

The user selects the required data categories and formats, then downloads the records and supporting metadata.

### 9.11.2 Complete user journey diagram

```
             SELECT STUDY AREA
                     |
                     v
              SELECT DATASETS
                     |
                     v
          UNIFIED HOTSPOT EXPLORER
                     |
                     v
            INSPECT OBSERVATIONS
                     |
                     v
             EXPLAINABLE MATCHING
                     |
                     v
              FRP COMPARISON
                     |
                     v
          BURNING-ACTIVITY CALENDAR
                     |
                     v
        EVIDENCE AND UNCERTAINTY REPORT
                     |
                     v
                 DATA EXPORT
```

Users should also be able to enter individual modules directly when they already know which analysis they need.

---

## 9.12 User Experience and Interface Requirements

### 9.12.1 Consistency

All modules should use consistent terminology.

For example, the application should not refer to the same record as a hotspot in one module, an event in another, and a fire incident in a third unless those concepts are explicitly distinguished.

### 9.12.2 Clear units

All measurements should have explicit units.

Examples:

- FRP: MW.
- Distance: km or m.
- Area: km² or m².
- Time difference: minutes.
- Temperature: K, where appropriate.
- Coordinates: degrees with an identified coordinate reference system.

### 9.12.3 Empty and error states

The application should explain why information is unavailable.

Examples:

- No observations found for selected filters.
- Footprint geometry unavailable for selected records.
- FRP operator not supported for this product configuration.
- Observation opportunity cannot be determined from the selected input data.
- No independent reference data available.
- Export could not be completed because an input validation failed.

An empty chart should not silently imply zero fire activity.

### 9.12.4 Performance

The interface should be designed to handle large datasets.

Potential techniques include:

- Server-side filtering.
- Pagination for observation tables.
- Spatial indexing.
- Map clustering for display only.
- Cached summary queries.
- Loading only the information needed for the selected view.
- Separate retrieval of detailed geometry when requested.

For large exports, the application can use a tracked export-job workflow that reports validation, processing, completion, and error states.

### 9.12.5 Accessibility

Important information should not depend on colour alone.

Use:

- Text labels.
- Clear legends.
- Distinct symbols.
- Readable contrast.
- Accessible chart descriptions.
- Keyboard-accessible navigation.
- Meaningful error messages.

Scientific users should be able to understand the application even when visual colour distinctions are difficult to perceive.

---

## 9.13 Current Prototype and Proposed Application

It is important to distinguish the existing technical foundation from the complete proposed application.

| Application component | Existing foundation | Further development |
| --- | --- | --- |
| Frontend | React, Vite, TypeScript application. | Complete the scientific navigation and analytical views. |
| Backend | FastAPI application. | Develop and integrate application-specific services. |
| Observation storage | SQLite-backed persistence and observation API. | Extend detailed provenance and metadata retrieval. |
| Data ingestion | Offline NOAA-20 VIIRS FIRMS CSV adapter and MODIS offline ingestion work. | Integrate validated full-product ingestion and additional platforms. |
| Unified hotspot explorer | Frontend and observation-query foundation. | Develop full map layers, filters, footprints, and selection panels. |
| Explainable matching | Baseline distance/time matching exists. | Add detailed candidate explanations, geometry metrics, and ambiguity visualization. |
| FRP comparison | Source measurement and research foundation. | Add comparison charts and validated observation-operator outputs. |
| Burning-activity calendar | Proposed feature. | Build coverage-aware daily and seasonal views. |
| Evidence and uncertainty report | Provenance and evaluation requirements are defined. | Develop result-level evidence generation and downloadable reports. |
| Data export | Structured backend and stored observations provide a foundation. | Implement validated multi-format export and metadata manifests. |

The existing application should be described according to what can actually be demonstrated.

For example, baseline matching should not be presented as footprint-aware matching until the geometric method has been implemented and evaluated.

Similarly, research on observation operators does not mean operator-processed FRP results are already available in the application.

---

## 9.14 Application Evaluation

The application should be evaluated for both usability and scientific correctness.

| Evaluation area | What to test |
| --- | --- |
| Navigation | Can different users reach the required analytical modules? |
| Explorer | Are the correct observations displayed after applying filters? |
| Sensor identification | Can users distinguish MODIS and VIIRS records? |
| Observation details | Are source metadata, units, and QA values displayed correctly? |
| Explainable matching | Does the interface show the actual matching evidence and configuration? |
| FRP comparison | Are original and derived measurements clearly distinguished? |
| Calendar | Are valid non-detections separated from missing observations? |
| Evidence report | Can results be traced to source data and processing runs? |
| Export | Are downloaded data and metadata complete and valid? |
| Performance | Can the application handle representative observation volumes? |
| Accessibility | Can users understand the main information without relying on colour alone? |

### 9.14.1 Example application test cases

| Test ID | User action | Expected behaviour |
| --- | --- | --- |
| UI-01 | Select MODIS only | Only selected MODIS observations are displayed. |
| UI-02 | Select VIIRS only | Only selected VIIRS observations are displayed. |
| UI-03 | Select both sensors | Both datasets are displayed with clear source identification. |
| UI-04 | Select a hotspot | Correct observation details are shown. |
| UI-05 | Open a candidate relationship | Matching metrics and thresholds are displayed. |
| UI-06 | Open a footprint-unavailable record | Geometry limitation is stated clearly. |
| UI-07 | Compare original and adjusted FRP | Source and derived measurements are visually distinguished. |
| UI-08 | Open a calendar day with no detections | Opportunity status is displayed rather than automatically claiming no fire. |
| UI-09 | Generate an evidence report | Source and processing information are retained. |
| UI-10 | Export selected observations | Export contains the selected records and appropriate metadata. |
| UI-11 | Export geographical data | Geometry and coordinate reference information are valid. |
| UI-12 | Change filters | Results update consistently and the selected configuration is visible. |

### 9.14.2 Usability evaluation

A small usability study can be conducted with representatives of the main personas.

Participants can be asked to complete tasks such as:

1. Find a specific observation.
2. Determine which sensor detected it.
3. Find its candidate relationships.
4. Explain why a candidate was retained.
5. Compare the original FRP measurements.
6. Determine whether the area was validly observed on a particular date.
7. Export the selected data.

Potential usability measures include:

- Task completion rate.
- Time required to complete each task.
- Number of user errors.
- Frequency of requests for assistance.
- User-reported understanding of matching and uncertainty.

A successful interface should not only present information. It should help users interpret that information correctly.

---

## 9.15 Future Application Extensions

The modular application can be extended with additional capabilities.

### A. Additional satellite sources

Support for additional sensors can help provide independent validation and complementary observation information.

Potential additions include Sentinel-2, Sentinel-3, ASTER, and other suitable sources.

Their different measurement characteristics and intended roles must be made explicit.

### B. Physical fire-event analysis

A separate event-analysis module may group related observations across sensors and time periods into estimated fire events.

Such an output must be labelled as an estimated event rather than a direct satellite observation.

### C. Historical anomaly analysis

The calendar and common-grid modules could be extended to identify unusual fire activity relative to an appropriately constructed historical baseline.

An anomaly must account for changes in valid observation opportunity and data availability.

### D. Advanced statistical analysis

Additional tools could include:

- Regional comparisons.
- Seasonal trends.
- Long-term changes.
- Statistical uncertainty summaries.
- Sensor-specific performance dashboards.

### E. Collaborative research

Future versions could support saved analyses, shared processing configurations, and team-based report review.

### F. Near-real-time monitoring

A future operational workflow could ingest available near-real-time data.

However, it must clearly distinguish near-real-time products from quality-controlled standard products and disclose their processing limitations.

---

## 9.16 Final Application Summary

The proposed application provides one interface for exploring satellite observations and understanding the scientific results of the harmonization framework.

| Application module | Main purpose | Main output |
| --- | --- | --- |
| User personas and workflows | Define user requirements and interactions. | User-centred application design. |
| Unified Hotspot Explorer | Display and filter MODIS and VIIRS observations. | Interactive geographical exploration. |
| Explainable Matching | Explain cross-sensor candidate relationships. | Matching evidence and ambiguity information. |
| FRP Comparison | Compare original and operator-processed measurements. | FRP charts and statistics. |
| Burning-Activity Calendar | Explore activity and opportunity over time. | Coverage-aware temporal summaries. |
| Evidence and Uncertainty Report | Explain the reliability and origin of results. | Traceable scientific report. |
| Data Export | Make observations and analysis available for reuse. | Reusable data and metadata files. |

The application should bring the scientific components together without concealing their differences.

A user must be able to move from a map location to an original satellite observation, from an observation to a candidate relationship, from that relationship to its measurement comparison, and from the final result to its evidence and uncertainty information.

**The central application principle is: every displayed result should be understandable, every derived result should be traceable, and every exported result should retain enough information to be independently interpreted.**

# 10. Implementation and Software Engineering

## 10.1 Introduction

The proposed application requires a software architecture capable of handling satellite-data ingestion, scientific processing, storage, analysis, visualization, and export.

The implementation is based on a modular full-stack architecture in which each component has a clearly defined responsibility.

The main technology choices are:

- **Frontend:** React, Vite, and TypeScript.
- **Backend:** Python, FastAPI, and Pydantic.
- **Database:** SQLite for the current prototype.
- **Scientific processing:** Python-based data and geospatial libraries.
- **Source-data storage:** Original satellite files stored separately from structured observation records.
- **Version control:** Git and GitHub.

The architecture should support offline processing, reproducible scientific experiments, and future integration with additional satellite products.

### 10.1.1 Software engineering objectives

| Objective | Implementation approach |
| --- | --- |
| Modularity | Separate ingestion, validation, matching, measurement, and aggregation modules. |
| Maintainability | Use clear package boundaries and reusable components. |
| Scalability | Design database queries and APIs to support increasing observation volumes. |
| Reproducibility | Record software versions, configurations, source identifiers, and processing runs. |
| Reliability | Implement structured validation, error handling, and automated testing. |
| Interoperability | Use standardized API contracts and common observation schemas. |
| Security | Protect credentials, validate input files, and restrict access to stored data. |
| Extensibility | Allow new sensors, products, and analysis methods to be added through separate adapters and modules. |

### 10.1.2 Overall software architecture

The application follows a client-server architecture.

```
                   USER
                    |
                    v
            REACT + VITE FRONTEND
                    |
                    v
               REST API
                    |
                    v
               FASTAPI
                 BACKEND
                    |
       +------------+-------------+
       |            |             |
       v            v             v
   INGESTION     SCIENTIFIC     DATA ACCESS
    MODULES      PROCESSING       MODULES
       |            |             |
       |       +----+----+        |
       |       |         |        |
       |       v         v        |
       |    MATCHING    FRP        |
       |               ANALYSIS   |
       |       |         |        |
       +-------+---------+--------+
                    |
                    v
              STORAGE LAYER
                 /     \
                v       v
          SQLite DB   Raw Files
                    |
                    v
              API RESPONSE
                    |
                    v
             FRONTEND VIEWS
                    |
                    v
          MAPS / CHARTS / REPORTS
```

The frontend communicates with the backend through APIs. The backend manages scientific calculations and database operations, while original satellite files remain separate from the structured records extracted from them.

---

## 10.2 Technology Stack

### 10.2.1 Frontend technologies

The frontend provides the interactive interface through which users explore satellite observations and analysis results.

| Technology | Purpose |
| --- | --- |
| React | Building reusable user-interface components. |
| Vite | Development server and frontend build tooling. |
| TypeScript | Static type checking and safer application development. |
| CSS | Layout, styling, and responsive design. |
| Mapping library | Displaying hotspots, footprints, and geographical layers. |
| Charting library | Creating FRP charts, histograms, and statistical visualizations. |
| HTTP client | Communicating with the backend APIs. |

#### A. React

React is responsible for building the application interface using reusable components.

Possible components include:

- `Dashboard`
- `HotspotExplorer`
- `ObservationDetails`
- `MatchingPanel`
- `FRPComparison`
- `BurningCalendar`
- `EvidenceReport`
- `ExportPanel`

A component should ideally have one primary responsibility.

For example, `ObservationDetails` should display the selected observation's information, while `MatchingPanel` should display candidate relationships and their supporting metrics.

This reduces duplication and makes individual components easier to test.

#### B. Vite

Vite provides the frontend development and build environment.

Its responsibilities include:

- Starting the local development server.
- Supporting development-time module updates.
- Managing frontend build processes.
- Producing optimized production assets.

Typical commands are:

```
# Start frontend development server
npm run dev

# Create production build
npm run build

# Run frontend linting, if configured
npm run lint
```

The exact available scripts should be taken from the project's `package.json`.

#### C. TypeScript

TypeScript adds static type checking to JavaScript.

It is useful because the application handles structured scientific records with many fields and different possible states.

For example:

```
export interface Observation {
  observation_id: string;
  sensor: "MODIS" | "VIIRS";

  platform: string;
  product_id: string;
  collection: string;

  latitude: number;
  longitude: number;

  acquisition_time: string;

  frp_raw: number | null;
  frp_unit: string | null;

  quality_status: string;
}
```

This interface defines the expected frontend representation of an observation.

The actual API contract should remain the authoritative definition. Frontend types should be generated from or tested against the backend schema where practical.

### 10.2.2 Backend technologies

The backend executes the scientific processing logic and manages persistent information.

| Technology | Purpose |
| --- | --- |
| Python | Main programming language for scientific processing. |
| FastAPI | Backend API framework. |
| Pydantic | Request validation and structured data models. |
| Uvicorn | ASGI server for running the application. |
| SQLAlchemy or direct SQLite access | Database interaction, depending on the selected implementation. |
| Pytest | Backend testing framework. |

#### A. Python

Python is suitable for the processing requirements because of its scientific, numerical, and geospatial ecosystem.

It can support:

- Satellite product decoding.
- Data cleaning.
- Spatial calculations.
- Temporal matching.
- FRP analysis.
- Statistical evaluation.
- Report generation.

The scientific algorithms should be implemented in reusable Python modules rather than being embedded directly inside API route functions.

#### B. FastAPI

FastAPI exposes the backend functionality through HTTP APIs.

Its responsibilities include:

- Accepting requests from the frontend.
- Validating request parameters.
- Calling the appropriate scientific services.
- Retrieving stored observations.
- Returning structured responses.
- Reporting processing errors.

For example, the frontend may request observations for a selected geographical region. FastAPI validates the request and calls the observation-query service.

#### C. Pydantic

Pydantic defines the structure of input and output data.

It can validate:

- Observation identifiers.
- Coordinates.
- Acquisition timestamps.
- Measurement values.
- Matching parameters.
- Export requests.
- Processing configurations.

This prevents invalid input from moving directly into the scientific processing modules.

### 10.2.3 Scientific and geospatial libraries

The scientific processing layer may use the following libraries:

| Library | Main purpose |
| --- | --- |
| NumPy | Numerical calculations and array operations. |
| Pandas | Tabular data processing. |
| GeoPandas | Geographical data structures and operations. |
| Shapely | Geometry operations, including intersections and polygon relationships. |
| PyProj | Coordinate transformations and geodesic calculations. |
| h5py | Reading HDF5 files. |
| netCDF4 | Working with NetCDF datasets. |
| xarray | Multidimensional scientific datasets. |
| Matplotlib | Scientific plots and figures. |
| Pytest | Automated testing. |

The actual dependencies should be limited to those required by the implemented modules and pinned in the project's dependency files.

**Important HDF format distinction:** MODIS Level-2 files commonly use the HDF-EOS2/HDF4 family. HDF4 is not the same as HDF5. The `h5py` library is intended for HDF5 and should not be assumed to read an HDF4 MODIS file. The ingestion adapter must use a reader compatible with the actual file format, such as an appropriate HDF4-capable tool or GDAL-supported driver.

The file format should be verified before selecting the decoder.

### 10.2.4 Database technology

The current prototype uses SQLite for structured observation persistence.

SQLite is useful for the initial implementation because:

- It is lightweight.
- It does not require a separate database server.
- It supports relational tables.
- It is easy to use in local development and offline experiments.
- It can be backed up as a database file.

A future multi-user or larger-scale deployment may benefit from PostgreSQL with PostGIS, especially when spatial queries and concurrent access become more demanding.

However, moving to a more complex database should be driven by actual requirements rather than introduced prematurely.

### 10.2.5 Technology-stack summary

| Layer | Current technology | Responsibility |
| --- | --- | --- |
| Frontend | React | User interface. |
| Frontend tooling | Vite | Development and production builds. |
| Frontend language | TypeScript | Type-safe application logic. |
| Backend language | Python | Scientific processing. |
| Backend framework | FastAPI | REST API. |
| Data validation | Pydantic | Structured input and output validation. |
| Database | SQLite | Persistent structured records. |
| Scientific computing | NumPy, Pandas, and related libraries | Data and statistical processing. |
| Geospatial processing | Shapely, GeoPandas, PyProj | Spatial calculations. |
| Testing | Pytest and frontend tests | Quality assurance. |
| Version control | Git and GitHub | Source management and collaboration. |

---

## 10.3 Backend Architecture

### 10.3.1 Why a modular backend?

The backend contains different types of work:

- Reading scientific file formats.
- Validating imported data.
- Storing raw-file information.
- Normalizing observations.
- Applying quality rules.
- Calculating observation relationships.
- Comparing FRP values.
- Generating aggregated results.
- Preparing exports.

Combining all this logic inside a single file or a small number of large API functions would make the application difficult to maintain.

The backend should therefore follow a layered modular architecture.

### 10.3.2 Proposed backend layers

```
             API LAYER
                 |
                 v
           SERVICE LAYER
                 |
                 v
         SCIENTIFIC MODULES
                 |
                 v
        REPOSITORY / DATA ACCESS
                 |
                 v
              DATABASE
```

Each layer has a specific responsibility.

**1. API layer**

Handles HTTP requests, response models, and request validation.

**2. Service layer**

Coordinates business workflows, such as running ingestion or requesting matching results.

**3. Scientific-processing layer**

Contains the actual scientific algorithms and data transformations.

**4. Data-access layer**

Handles reading and writing structured database records.

**5. Storage layer**

Stores persistent records and references to source files.

### 10.3.3 Proposed backend module organization

| Module | Responsibility |
| --- | --- |
| `ingestion` | Product-specific adapters and import workflows. |
| `preservation` | Raw file references, checksums, and source metadata. |
| `observations` | Common observation representation and queries. |
| `quality` | Validation and product-specific quality interpretation. |
| `opportunity` | Coverage, cloud, and valid-observation states. |
| `matching` | Baseline and footprint-aware candidate generation. |
| `measurements` | FRP comparison and observation operators. |
| `aggregation` | Common-grid analysis and temporal summaries. |
| `evaluation` | Metrics, sensitivity analysis, and experimental reports. |
| `evidence` | Processing provenance and uncertainty information. |
| `exports` | CSV, JSON, GeoJSON, GeoPackage, and report generation. |

### 10.3.4 Data ingestion service

The ingestion service selects an appropriate adapter based on the input product and format.

Conceptually:

```
def ingest_file(file_path, product_id):
    adapter = get_adapter(product_id)

    raw_asset = preserve_original_file(file_path)

    decoded_records = adapter.read(file_path)

    observations = normalize_records(
        decoded_records
    )

    validate_observations(observations)

    return save_ingestion_results(
        raw_asset,
        observations
    )
```

This example demonstrates the intended modular responsibility.

The actual implementation must also handle unsupported files, decoding errors, incomplete records, and storage failures.

The ingestion service should not silently interpret a failed file as an empty dataset.

### 10.3.5 Scientific processing service

Scientific algorithms should be independently callable without requiring an HTTP request.

For example:

```
def run_matching(
    modis_observations,
    viirs_observations,
    configuration
):
    candidates = generate_candidates(
        modis_observations,
        viirs_observations,
        configuration
    )

    return evaluate_candidates(candidates)
```

This separation makes the matching algorithm easier to test, benchmark, and reuse.

A command-line script, automated test, and API endpoint should all be able to call the same underlying scientific function.

### 10.3.6 Error handling

The backend should use structured errors.

| Error category | Example | Expected behaviour |
| --- | --- | --- |
| Input error | Invalid coordinates | Reject the invalid input and explain the issue. |
| File error | Unsupported HDF format | Report the decoder incompatibility. |
| Metadata error | Missing product identifier | Prevent unsuitable processing. |
| Processing error | Invalid footprint geometry | Preserve the source record and report the failure. |
| Database error | Storage transaction fails | Roll back the incomplete operation. |
| Configuration error | Unsupported operator/product combination | Reject the request with a clear explanation. |
| Export error | Invalid geometry during export | Report the affected record or fail safely. |

The system must not hide errors by returning plausible-looking zero values.

---

## 10.4 Frontend Architecture

### 10.4.1 Purpose

The frontend presents the scientific outputs generated by the backend through an interactive user interface.

The frontend should not contain duplicate implementations of the matching algorithm, FRP observation operators, or core quality-control rules.

These calculations should remain in the backend.

### 10.4.2 Component-based architecture

The frontend should be divided into reusable components and feature-specific pages.

```
                 APPLICATION
                      |
                      v
                  APP ROUTER
                      |
       +--------------+---------------+
       |              |               |
       v              v               v
   DASHBOARD       EXPLORER         ANALYSIS
                      |               |
              +-------+-------+       |
              |       |       |       |
              v       v       v       v
             MAP   FILTERS  DETAILS MATCHING
                                      |
                                  +---+---+
                                  |       |
                                  v       v
                                 FRP   CALENDAR
                                      |
                                      v
                                  EVIDENCE
                                      |
                                      v
                                    EXPORT
```

### 10.4.3 Suggested frontend directory structure

| Directory | Responsibility |
| --- | --- |
| `components/` | Reusable interface components. |
| `pages/` | Main application pages. |
| `features/` | Feature-specific components and logic. |
| `services/` | API communication. |
| `hooks/` | Reusable React hooks. |
| `types/` | TypeScript data interfaces. |
| `utils/` | Shared formatting and helper functions. |
| `styles/` | Global and component-level styling. |
| `assets/` | Static visual resources. |

### 10.4.4 API communication

The frontend should communicate with the backend through a dedicated API layer rather than placing direct HTTP calls throughout the interface.

For example:

```
export async function getObservations(
  studyAreaId: string,
  startDate: string,
  endDate: string
): Promise<Observation[]> {
  const params = new URLSearchParams({
    study_area_id: studyAreaId,
    start_date: startDate,
    end_date: endDate
  });

  const response = await fetch(
    `/api/v1/observations?${params.toString()}`
  );

  if (!response.ok) {
    throw new Error(
      `Unable to retrieve observations: ${response.status}`
    );
  }

  const result = await response.json();

  return result.data;
}
```

This is a simplified example. The actual implementation should validate the response structure and support pagination and error handling.

### 10.4.5 State management

The frontend should distinguish different types of state.

| State type | Example |
| --- | --- |
| Application state | Selected study area. |
| Filter state | Sensor, platform, date range, and quality filters. |
| Map state | Map position, visible layers, selected observation. |
| Analysis state | Selected matching run or FRP comparison. |
| Server state | Observations and candidate relationships retrieved from the API. |
| UI state | Loading indicators, open panels, and error messages. |

Server data should be refreshed when the relevant query parameters change.

The application should avoid maintaining independent copies of the same scientific result in multiple components.

### 10.4.6 Loading, empty, and error states

Each major page should support:

- Loading state.
- Successful result state.
- Empty result state.
- Partial-data state.
- Error state.
- Stale-data or outdated-run indication, where relevant.

For instance, an FRP chart with no comparable candidate measurements should explain that suitable paired data are unavailable rather than display an empty chart without context.

### 10.4.7 Frontend performance

The frontend should avoid loading every observation and geometry record at once.

Recommended techniques include:

- Server-side filtering.
- Pagination.
- Map-based viewport queries.
- Lazy loading of detailed footprint geometry.
- Caching of reusable summary data.
- Efficient chart-data aggregation.
- Avoiding unnecessary React re-renders.
- Clustering for map display at low zoom levels.

Visual clustering must remain a user-interface feature and should not replace the scientific event-inference process.

---

## 10.5 Database Design

### 10.5.1 Database objectives

The database should support:

1. Persistent storage of source-file metadata.
2. Common observation records.
3. Quality-control results.
4. Observation-opportunity information.
5. Candidate relationships.
6. Original and derived measurements.
7. Processing-run provenance.
8. Aggregated analytical results.

The database must preserve the relationship between an observation and the source asset from which it was extracted.

### 10.5.2 Current database

The existing prototype uses SQLite for observation persistence and provides a read-only observation-query API.

This provides a useful foundation for the initial application.

The following database design is a proposed extension of that foundation. The presence of these logical entities does not mean that every table has already been created.

### 10.5.3 Proposed logical entities

| Entity | Purpose |
| --- | --- |
| `study_areas` | Stores geographical study-area definitions. |
| `ingestion_batches` | Tracks groups of imported files. |
| `raw_assets` | Stores original-file metadata and storage references. |
| `ingestion_runs` | Records individual import operations. |
| `observations` | Stores normalized MODIS and VIIRS observation records. |
| `quality_results` | Stores validation outcomes and quality information. |
| `observation_opportunities` | Stores coverage and valid-observation states. |
| `candidate_associations` | Stores cross-sensor candidate relationships. |
| `measurement_results` | Stores FRP and other derived measurements. |
| `processing_runs` | Records processing configurations and software versions. |
| `aggregation_results` | Stores common-grid and temporal summaries. |
| `export_jobs` | Records generated exports and their metadata. |

### 10.5.4 Entity relationship diagram

```
             STUDY_AREA
                 |
                 v
            PROCESSING_RUN
                 |
         +-------+-------+
         |               |
         v               v
    INGESTION_RUN     ANALYSIS RUN
         |               |
         v               |
      RAW_ASSET           |
         |               |
         v               |
     OBSERVATION <--------+
         |
   +-----+-------+-----------+
   |             |           |
   v             v           v
 QC_RESULT   OPPORTUNITY  MEASUREMENT
                 |
                 |
                 v
          CANDIDATE_ASSOCIATION
                 |
                 v
          AGGREGATION_RESULT
                 |
                 v
              EXPORT_JOB
```

This is a simplified logical diagram. In implementation, an opportunity record may be associated with a geographical cell and time interval rather than a single detected observation. A candidate association must also link two observations through separate foreign-key references.

### 10.5.5 Observation table

The observation table is one of the most important entities.

A conceptual structure is:

| Field | Type | Description |
| --- | --- | --- |
| `id` | TEXT | Unique internal identifier. |
| `raw_asset_id` | TEXT | Reference to the original file. |
| `source_record_id` | TEXT | Identifier of the original record, if available. |
| `sensor` | TEXT | MODIS or VIIRS. |
| `platform` | TEXT | Satellite platform. |
| `product_id` | TEXT | Original product. |
| `collection` | TEXT | Product collection. |
| `latitude` | REAL | Latitude. |
| `longitude` | REAL | Longitude. |
| `acquisition_time` | TEXT | Standardized UTC timestamp. |
| `frp_raw` | REAL | Original FRP measurement. |
| `frp_unit` | TEXT | Measurement unit. |
| `confidence_raw` | TEXT | Original confidence representation. |
| `confidence_scheme` | TEXT | Source confidence scheme. |
| `source_qa` | TEXT/JSON | Original QA information. |
| `footprint_geometry` | BLOB/TEXT | Geometry when available. |
| `decoder_version` | TEXT | Decoder version. |
| `created_at` | TEXT | Internal creation time. |

Optional fields should remain nullable when the source product does not provide them.

A missing FRP value should not be stored as zero.

Likewise, an unavailable confidence value must not be assigned an arbitrary numerical value.

### 10.5.6 Raw assets table

The raw asset table stores information about the original input files.

Recommended fields:

- `id`
- `original_filename`
- `source`
- `product_id`
- `collection`
- `platform`
- `file_size`
- `sha256`
- `download_time`
- `acquisition_start`
- `acquisition_end`
- `storage_location`
- `ingestion_status`

The raw files themselves should be stored outside the ordinary observation rows.

This avoids duplicating large satellite files in the database and makes it easier to preserve original inputs.

### 10.5.7 Candidate-association table

The candidate-association table stores relationships between observations.

| Field | Type | Description |
| --- | --- | --- |
| `id` | TEXT | Candidate identifier. |
| `modis_observation_id` | TEXT | MODIS observation reference. |
| `viirs_observation_id` | TEXT | VIIRS observation reference. |
| `matching_method` | TEXT | Baseline or footprint-aware method. |
| `distance_km` | REAL | Centre distance. |
| `time_difference_minutes` | REAL | Acquisition-time difference. |
| `intersection_area` | REAL | Overlapping area, where available. |
| `iou` | REAL | Intersection over Union, where available. |
| `smaller_footprint_overlap` | REAL | Smaller-footprint overlap. |
| `relationship_status` | TEXT | Candidate status. |
| `processing_run_id` | TEXT | Processing run reference. |
| `created_at` | TEXT | Creation timestamp. |

A uniqueness rule should be scoped carefully.

The same pair of observations may be evaluated under different configurations or matching methods. Those results must not overwrite each other.

### 10.5.8 Measurement-results table

Original measurements and derived measurements should remain separate.

Recommended fields:

- `id`
- `observation_id`
- `measurement_type`
- `original_value`
- `derived_value`
- `unit`
- `method_name`
- `method_version`
- `operator_configuration`
- `uncertainty_information`
- `processing_run_id`

This approach supports future methods without changing the original observation record.

### 10.5.9 Processing-runs table

Every major processing operation should have a processing-run record.

Recommended fields:

- `id`
- `method_name`
- `method_version`
- `configuration`
- `input_manifest`
- `software_version`
- `code_commit`
- `started_at`
- `completed_at`
- `run_status`
- `error_summary`
- `output_manifest`

This information is necessary for reproducibility.

### 10.5.10 Database indexes

As the observation table grows, query performance becomes important.

Useful indexes may include:

| Index | Purpose |
| --- | --- |
| `sensor, platform` | Sensor-specific queries. |
| `product_id, collection` | Product filtering. |
| `acquisition_time` | Temporal filtering. |
| `study_area_id, acquisition_time` | Study-area queries. |
| `raw_asset_id` | Source-file lookup. |
| `modis_observation_id` | Candidate relationship lookup. |
| `viirs_observation_id` | Candidate relationship lookup. |
| `processing_run_id` | Analysis provenance lookup. |

For SQLite, use appropriate ordinary and composite indexes initially.

If detailed spatial queries become a performance bottleneck, a suitable spatial indexing or database extension can be introduced.

### 10.5.11 SQLite now, PostGIS later

SQLite is a reasonable choice for the current prototype and a limited offline demonstration.

A future transition to PostgreSQL and PostGIS may be appropriate when the application needs:

- Multiple concurrent users.
- Large spatial datasets.
- Advanced spatial indexing.
- More complex geographical queries.
- Greater database concurrency.
- Server-based deployment.

The scientific services should access the database through a repository or data-access abstraction so that a future database migration does not require rewriting the scientific algorithms.

---

## 10.6 API Contracts

### 10.6.1 What is an API contract?

An API contract defines how the frontend and backend exchange data.

It specifies:

- Available endpoints.
- HTTP methods.
- Request parameters.
- Request-body structure.
- Response structure.
- Data types.
- Error formats.
- Pagination behaviour.

A consistent contract prevents the frontend and backend from developing incompatible assumptions.

### 10.6.2 API versioning

The API should use a versioned route structure:

```
/api/v1/
```

This allows future changes without silently breaking existing frontend functionality.

### 10.6.3 Proposed endpoint groups

The following endpoints are proposed application contracts. They are design recommendations and should not be described as already implemented unless verified in the actual backend.

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/v1/observations` | GET | Retrieve filtered observations. |
| `/api/v1/observations/{id}` | GET | Retrieve one observation. |
| `/api/v1/study-areas` | GET | Retrieve available study areas. |
| `/api/v1/ingestion-runs` | POST | Request an ingestion operation. |
| `/api/v1/ingestion-runs/{id}` | GET | Retrieve ingestion status. |
| `/api/v1/processing-runs` | GET | Retrieve processing history. |
| `/api/v1/matching-runs` | POST | Request a matching run. |
| `/api/v1/matching-runs/{id}` | GET | Retrieve matching-run details. |
| `/api/v1/candidate-associations` | GET | Retrieve candidate relationships. |
| `/api/v1/measurement-results` | GET | Retrieve original and derived measurements. |
| `/api/v1/opportunities` | GET | Retrieve observation-opportunity information. |
| `/api/v1/aggregations` | GET | Retrieve common-grid summaries. |
| `/api/v1/evidence-reports` | POST | Generate an evidence report. |
| `/api/v1/exports` | POST | Request a data export. |
| `/api/v1/exports/{id}` | GET | Retrieve export status and metadata. |

### 10.6.4 Observation request contract

Example request:

```
GET /api/v1/observations?study_area_id=area_01&sensor=VIIRS&start_date=2026-01-01&end_date=2026-01-31
```

Example response:

```
{
  "data": [
    {
      "observation_id": "obs_001",
      "sensor": "VIIRS",
      "platform": "NOAA-20",
      "product_id": "VJ114IMG",
      "collection": "2",
      "latitude": 26.9124,
      "longitude": 75.7873,
      "acquisition_time": "2026-01-10T08:35:00Z",
      "frp_raw": 12.4,
      "frp_unit": "MW",
      "confidence_raw": "high",
      "confidence_scheme": "source_product_scheme",
      "quality_status": "VALID"
    }
  ],
  "pagination": {
    "limit": 100,
    "offset": 0,
    "total": 1
  }
}
```

The coordinates and measurement shown are illustrative, not an actual satellite observation.

The response should use explicit units, preserve the original confidence scheme, and distinguish missing values from zero.

### 10.6.5 Matching-run request contract

Example request:

```
{
  "study_area_id": "area_01",
  "modis_product": "MOD14",
  "viirs_product": "VJ114IMG",
  "matching_method": "footprint_aware",
  "spatial_configuration": {
    "maximum_distance_km": 2.0,
    "minimum_iou": 0.1
  },
  "temporal_configuration": {
    "maximum_difference_minutes": 30
  },
  "geometry_method": "pixel_polygon"
}
```

This is an illustrative configuration. The exact matching fields and allowed ranges must be defined by the implemented scientific method.

Example asynchronous response for a larger processing operation:

```
{
  "run_id": "matching_run_001",
  "status": "QUEUED",
  "matching_method": "footprint_aware",
  "created_at": "2026-01-10T10:00:00Z"
}
```

The actual run status could progress through:

```
QUEUED
   |
   v
RUNNING
   |
   +----------+
   |          |
   v          v
COMPLETED   FAILED
```

For small operations, the backend may return the result directly. For larger operations, a tracked processing-run mechanism is preferable.

### 10.6.6 Candidate-association response contract

Example:

```
{
  "candidate_id": "candidate_001",
  "modis_observation_id": "modis_001",
  "viirs_observation_id": "viirs_001",
  "matching_method": "footprint_aware",
  "spatial_metrics": {
    "centre_distance_km": 0.62,
    "intersection_area_km2": 0.08,
    "iou": 0.12,
    "smaller_footprint_overlap": 0.84
  },
  "temporal_metrics": {
    "time_difference_minutes": 12.0
  },
  "relationship_status": "CANDIDATE",
  "processing_run_id": "matching_run_001"
}
```

These values illustrate the contract structure only.

### 10.6.7 FRP-result response contract

Example:

```
{
  "measurement_result_id": "measurement_001",
  "observation_id": "obs_001",
  "measurement_type": "frp",
  "original_value": 12.4,
  "derived_value": null,
  "unit": "MW",
  "method_name": null,
  "method_version": null,
  "uncertainty_information": null
}
```

The `derived_value` and method fields remain null until a valid method has actually generated a result.

### 10.6.8 Common response conventions

All API responses should use consistent conventions.

**Successful response:**

```
{
  "data": {},
  "metadata": {
    "api_version": "v1"
  }
}
```

**Error response:**

```
{
  "error": {
    "code": "INVALID_PARAMETER",
    "message": "The supplied spatial threshold is invalid.",
    "details": {
      "field": "maximum_distance_km"
    }
  }
}
```

**Important conventions:**

- Use standard HTTP status codes.
- Use ISO 8601 timestamps.
- Use UTC for standardized timestamps.
- Include units for physical measurements.
- Use null for unavailable measurements.
- Include pagination for large result sets.
- Return meaningful error messages.
- Keep the same field names across related endpoints.
- Version the API contract.

FastAPI's generated OpenAPI documentation can be used to inspect and communicate the API schema.

---

## 10.7 Testing and Quality Assurance

### 10.7.1 Why testing matters

A scientifically incorrect result can still appear visually convincing.

Therefore, testing must verify both software behaviour and scientific calculations.

The testing strategy should cover:

1. Individual functions.
2. Module integration.
3. API contracts.
4. Scientific algorithm correctness.
5. Frontend behaviour.
6. Complete application workflows.
7. Reproducibility.

### 10.7.2 Backend unit tests

Unit tests verify individual functions independently.

Examples:

| Module | Example tests |
| --- | --- |
| Ingestion | Correct decoding of supported file fixtures. |
| Schema | Required fields and valid data types. |
| QC | Correct handling of invalid coordinates and timestamps. |
| Matching | Correct Haversine distances and time differences. |
| Geometry | Correct polygon intersection and IoU calculations. |
| Opportunity | Correct classification of supported opportunity states. |
| FRP | Correct equations, input constraints, and units. |
| Aggregation | Correct grid assignment and summary calculations. |
| Export | Correct output structure and metadata. |

A unit test should use small, controlled inputs so the expected output can be calculated independently.

### 10.7.3 Scientific validation tests

Scientific calculations require tests using known results or carefully constructed test cases.

Examples:

**A. Haversine tests**

Use known coordinate pairs and check the calculated distance against an independently calculated expected value.

**B. Geometry tests**

Create two simple polygons with known intersection areas and test the IoU calculation.

**C. Temporal tests**

Use known timestamps and verify time differences at minute, hour, and date boundaries.

**D. FRP operator tests**

Reproduce the published method's documented equations and examples within its supported configuration.

**E. Opportunity tests**

Construct controlled cases for valid observations, clouds, missing coverage, and unknown information.

**F. Aggregation tests**

Verify that known observations are assigned to the correct grid cells and that summary values follow the documented aggregation rule.

### 10.7.4 Integration tests

Integration tests verify that multiple modules work together.

Examples:

- Ingestion to observation persistence.
- Raw asset to observation provenance.
- Observation query to API response.
- QC to matching eligibility.
- Matching run to candidate persistence.
- FRP processing to measurement-result storage.
- Export service to generated file.
- Processing run to evidence report.

The same input file should not produce duplicate observations when imported repeatedly under an identical ingestion policy.

### 10.7.5 API contract tests

Test the backend API for:

- Correct HTTP methods.
- Valid and invalid request payloads.
- Proper response models.
- Correct status codes.
- Pagination behaviour.
- Missing record behaviour.
- Unsupported configurations.
- Database failure handling.

Frontend types should be consistent with the actual backend response schema.

### 10.7.6 Frontend tests

Frontend testing should verify that:

- Filters work correctly.
- Observation details display the correct information.
- Sensor labels are correct.
- Loading and error states are handled.
- Charts show the correct units.
- Candidate relationships display their actual evidence.
- Calendar states distinguish unavailable information from non-detections.
- Export controls use the selected filters.

### 10.7.7 End-to-end tests

End-to-end tests verify the complete workflow.

An example test:

```
Open Application
      |
      v
Select Study Area
      |
      v
Load MODIS and VIIRS Observations
      |
      v
Select One Observation
      |
      v
Open Candidate Relationships
      |
      v
Inspect Matching Evidence
      |
      v
Open FRP Comparison
      |
      v
Generate Evidence Report
      |
      v
Export Selected Results
```

The test should verify that the same observation identifiers and processing-run identifiers remain consistent throughout the workflow.

### 10.7.8 Regression testing

Regression tests ensure that previously working functionality does not break when new components are introduced.

For this project, regression tests are particularly important when:

- Changing the observation schema.
- Adding a new product decoder.
- Changing matching thresholds.
- Introducing footprint geometry.
- Updating FRP calculations.
- Modifying the database schema.
- Changing API response fields.

Synthetic fixtures should be retained as stable regression inputs.

### 10.7.9 Testing layers summary

| Testing level | Main objective | Tools or approach |
| --- | --- | --- |
| Unit | Verify individual functions. | Pytest and frontend test tools. |
| Integration | Verify module interaction. | Pytest and test database. |
| Scientific | Verify mathematical and product-specific results. | Reference values and controlled fixtures. |
| API | Verify request and response contracts. | FastAPI test client. |
| Frontend | Verify component behaviour. | React testing tools. |
| End-to-end | Verify complete user workflows. | Browser automation. |
| Regression | Protect existing functionality. | Automated test suite and fixtures. |

### 10.7.10 Testing requirements

The following conditions should be mandatory:

- All core scientific calculations have tests.
- Invalid source data does not silently enter analysis.
- Failed processing runs are recorded.
- Original data remain unchanged.
- Matching outputs are deterministic for identical inputs and settings.
- Exported measurements retain their units.
- API errors are understandable.
- The frontend build completes successfully.
- Important end-to-end workflows are verified.

Earlier development reports recorded a test run with 110 passing tests and one Starlette deprecation warning. This is historical progress, not a substitute for running the test suite again against the final code commit.

---

## 10.8 Deployment Architecture

### 10.8.1 Development environment

During development, the frontend and backend can be run independently.

A typical local setup is:

```
       FRONTEND
       Vite Server
       Port 5173
           |
           | HTTP API Requests
           |
           v
       BACKEND
       FastAPI
       Port 8000
           |
           v
        SQLite
           |
           v
     Raw File Storage
```

The exact ports may vary depending on the development environment and configuration.

### 10.8.2 Environment configuration

Environment-specific settings should be stored outside the source code.

A `.env.example` file should document the required variables.

For example:

```
APP_ENV=development

DATABASE_URL=sqlite:///./data/project.db

RAW_DATA_DIR=./data/raw

API_HOST=127.0.0.1
API_PORT=8000

FIRMS_MAP_KEY=
ENABLE_LIVE_FIRMS=false
```

These are proposed configuration names. The actual names should match the application settings implementation.

The real `.env` file should:

- Remain local or in a protected secret store.
- Be excluded from Git.
- Never be included in public example output.
- Be populated only with the necessary credentials.

The live FIRMS ingestion boundary should remain disabled unless explicitly enabled and provided with valid credentials.

Offline fixtures should remain available so that the main application can be demonstrated and tested without making live NASA requests.

### 10.8.3 Production deployment

A future deployment can use the following architecture:

```
                  USER
                   |
                   v
              WEB SERVER
                   |
           +-------+-------+
           |               |
           v               v
      FRONTEND          FASTAPI
      STATIC FILES      APPLICATION
                           |
                +----------+----------+
                |          |          |
                v          v          v
              SQLite   FILE STORAGE  WORKERS
                |          |          |
                +----------+----------+
                           |
                           v
                    ANALYSIS RESULTS
```

For a limited demonstration, the current frontend/backend architecture and SQLite may be sufficient.

For larger or multi-user deployments, consider:

- PostgreSQL/PostGIS.
- Separate processing workers.
- Persistent file storage.
- Database backups.
- Authentication and authorization.
- Centralized application logs.
- Monitoring and error reporting.
- Automated deployment pipelines.

### 10.8.4 Why not introduce microservices immediately?

The project does not initially require separate network services for ingestion, matching, FRP processing, and aggregation.

A modular monolithic backend is simpler to:

- Develop.
- Debug.
- Deploy.
- Test.
- Demonstrate.
- Maintain within a student project.

Its modules can be separated into independent services later if scaling or operational requirements justify the additional complexity.

### 10.8.5 Deployment checklist

Before a public demonstration:

- [ ]  Frontend production build succeeds.
- [ ]  Backend starts successfully.
- [ ]  Database migrations or initialization complete.
- [ ]  Required scientific dependencies are installed.
- [ ]  Sample data are available.
- [ ]  Raw-data storage is persistent.
- [ ]  Environment variables are configured.
- [ ]  Live external requests are disabled unless required.
- [ ]  API connectivity works from the frontend.
- [ ]  Error handling is tested.
- [ ]  Export functionality is verified.
- [ ]  Database and source data are backed up.
- [ ]  No credentials or private files are exposed.

---

## 10.9 GitHub Repository Structure

### 10.9.1 Why repository organization matters

A clear repository structure helps developers understand where functionality belongs and how modules interact.

It also improves:

- Collaboration.
- Code review.
- Testing.
- Maintenance.
- Scientific reproducibility.
- Onboarding of new contributors.

The repository should distinguish application code, scientific processing, tests, documentation, configurations, and sample data.

### 10.9.2 Recommended repository structure

The following is a target structure based on the existing React/FastAPI project. It should be adapted to the files that already exist rather than copying every directory or moving files unnecessarily.

```
project/
│
├── frontend/
│   │
│   ├── public/
│   │
│   ├── src/
│   │   ├── assets/
│   │   │
│   │   ├── components/
│   │   │   ├── common/
│   │   │   ├── maps/
│   │   │   ├── charts/
│   │   │   └── layout/
│   │   │
│   │   ├── pages/
│   │   │   ├── Dashboard/
│   │   │   ├── HotspotExplorer/
│   │   │   ├── Matching/
│   │   │   ├── FRPComparison/
│   │   │   ├── ActivityCalendar/
│   │   │   ├── EvidenceReport/
│   │   │   └── DataExport/
│   │   │
│   │   ├── features/
│   │   │   ├── observations/
│   │   │   ├── matching/
│   │   │   ├── measurements/
│   │   │   └── opportunity/
│   │   │
│   │   ├── services/
│   │   │   └── api/
│   │   │
│   │   ├── hooks/
│   │   ├── types/
│   │   ├── utils/
│   │   └── styles/
│   │
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── backend/
│   │
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── logging.py
│   │   │
│   │   ├── models/
│   │   │
│   │   ├── schemas/
│   │   │
│   │   ├── repositories/
│   │   │
│   │   ├── services/
│   │   │
│   │   ├── ingestion/
│   │   │   ├── modis/
│   │   │   ├── viirs/
│   │   │   └── firms/
│   │   │
│   │   ├── processing/
│   │   │   ├── quality/
│   │   │   ├── opportunity/
│   │   │   ├── matching/
│   │   │   ├── measurements/
│   │   │   └── aggregation/
│   │   │
│   │   ├── evaluation/
│   │   │
│   │   ├── evidence/
│   │   │
│   │   ├── exports/
│   │   │
│   │   └── main.py
│   │
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   ├── scientific/
│   │   ├── api/
│   │   └── fixtures/
│   │
│   ├── migrations/
│   │
│   └── requirements.txt
│
├── scripts/
│   ├── extract_fire_pixels.py
│   ├── run_baseline_matching.py
│   ├── run_evaluation_demo.py
│   └── generate_reports.py
│
├── data/
│   ├── manifests/
│   ├── synthetic/
│   └── sample/
│
├── configs/
│   ├── baseline.yaml
│   ├── footprint_matching.yaml
│   ├── frp_operator.yaml
│   └── evaluation.yaml
│
├── docs/
│   ├── architecture/
│   ├── methodology/
│   ├── data_dictionary.md
│   ├── api_contracts.md
│   ├── setup_guide.md
│   └── reproducibility.md
│
├── reports/
│   ├── matching/
│   ├── frp/
│   ├── opportunity/
│   └── evaluation/
│
├── .github/
│   └── workflows/
│       └── tests.yml
│
├── .env.example
├── .gitignore
├── README.md
└── LICENSE
```

The tree represents a proposed organization. Existing modules and scripts should be retained and placed according to their actual responsibility.

### 10.9.3 Folder responsibilities

| Folder | Responsibility |
| --- | --- |
| `frontend/` | Complete React application. |
| `backend/app/api/` | API routes and request handling. |
| `backend/app/models/` | Database models. |
| `backend/app/schemas/` | Pydantic data contracts. |
| `backend/app/repositories/` | Database read/write operations. |
| `backend/app/ingestion/` | Satellite-specific product adapters. |
| `backend/app/processing/` | Scientific algorithms. |
| `backend/app/evaluation/` | Experiments and evaluation metrics. |
| `backend/app/evidence/` | Provenance and uncertainty reporting. |
| `backend/app/exports/` | Export generation. |
| `backend/tests/` | Automated backend tests. |
| `scripts/` | Command-line processing and experiment scripts. |
| `data/` | Small, controlled, or synthetic test data and manifests. |
| `configs/` | Version-controlled experiment configurations. |
| `docs/` | Technical and scientific documentation. |
| `reports/` | Generated experimental results. |
| `.github/workflows/` | Automated GitHub Actions workflows. |

Large original satellite granules should generally not be committed to the repository. Store their metadata, checksums, retrieval instructions, and permitted sample files instead.

### 10.9.4 Git branching strategy

A simple branching strategy is sufficient.

```
main
 |
 +---- feature/data-ingestion
 |
 +---- feature/footprint-matching
 |
 +---- feature/frp-analysis
 |
 +---- feature/frontend-explorer
 |
 +---- fix/observation-schema
```

Recommended practices:

- Keep `main` in a working state.
- Create a separate branch for significant new functionality.
- Use descriptive commit messages.
- Run tests before merging.
- Review changes that affect scientific calculations.
- Never commit secrets or large unapproved source datasets.

### 10.9.5 Commit-message examples

```
feat: add MODIS HDF4 ingestion adapter

feat: implement footprint intersection metrics

feat: add FRP operator comparison service

fix: correct acquisition timestamp parsing

test: add geometry matching regression cases

docs: update observation schema documentation
```

These messages make the history easier to search and understand.

### 10.9.6 Continuous integration

GitHub Actions can automatically run tests when code is pushed or a pull request is opened.

A basic CI workflow should:

1. Set up the Python environment.
2. Install backend dependencies.
3. Run backend tests.
4. Install frontend dependencies.
5. Build the frontend.
6. Report failures.

An illustrative workflow:

```
name: Project CI

on:
  push:
  pull_request:

jobs:
  backend-tests:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        run: |
          pip install -r backend/requirements.txt

      - name: Run backend tests
        run: |
          pytest backend/tests

  frontend-build:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: "22"
          cache: "npm"
          cache-dependency-path: frontend/package-lock.json

      - name: Install frontend dependencies
        run: npm ci --prefix frontend

      - name: Build frontend
        run: npm --prefix frontend run build
```

This example demonstrates a proposed CI structure. The Python and Node versions must be selected to match the actual pinned project dependencies and supported runtime.

The workflow should also be extended with any special system packages required by HDF4/HDF-EOS readers.

### 10.9.7 Repository documentation

The repository README should provide:

- Project overview.
- Research problem.
- Main features.
- System architecture.
- Technology stack.
- Installation instructions.
- Environment setup.
- How to run the frontend.
- How to start the backend.
- How to execute sample processing workflows.
- How to run tests.
- Product and collection information.
- Data-source references.
- Current implementation status.
- Known limitations.
- Team and contribution information.

The README should clearly distinguish implemented functionality from planned methodology.

---

## 10.10 Security and Data Integrity

### 10.10.1 Credential management

External data-source credentials must never be committed to GitHub.

Use:

- Local environment variables.
- `.env` files excluded through `.gitignore`.
- Repository secrets for automated workflows, when required.
- Protected deployment configuration.

The example environment file should contain placeholder values only.

### 10.10.2 File-ingestion security

Satellite-file ingestion must include:

- File-type validation.
- File-size limits.
- Safe file naming.
- Storage-path validation.
- Controlled archive extraction.
- Protection against path traversal.
- Rejection of unsupported or suspicious files.
- Preservation of the original source checksum.

Uploaded files should not be trusted simply because their names use recognized satellite-product extensions.

### 10.10.3 Database integrity

Important database operations should use transactions.

For example, an ingestion operation should not mark itself successful if the raw asset record was created but observation persistence failed.

Foreign-key constraints should be enabled where supported.

Deletion or replacement of source data should be controlled so that derived results do not silently become detached from their original inputs.

### 10.10.4 Data integrity principles

- Keep raw assets immutable.
- Store transformations as derived records.
- Use stable observation identifiers.
- Preserve original metadata.
- Record processing versions.
- Validate numerical and geographical values.
- Track warnings and exclusions.
- Preserve export manifests.

---

## 10.11 Implementation Roadmap

Software implementation should follow the dependencies between the scientific modules.

The recommended sequence is:

| Phase | Main development work | Expected outcome |
| --- | --- | --- |
| Phase 1 | Stabilize data models, ingestion, raw-file preservation, and API contracts. | Reliable observation foundation. |
| Phase 2 | Complete MODIS and VIIRS product adapters and product-aware QC. | Consistent source observations. |
| Phase 3 | Strengthen baseline matching and add footprint-aware matching. | Candidate-association engine. |
| Phase 4 | Add explicit many-to-many relationships and opportunity information. | Explainable cross-sensor results. |
| Phase 5 | Implement and test FRP observation operators. | Sensor-aware measurement analysis. |
| Phase 6 | Add common-grid analysis and temporal summaries. | Regional activity outputs. |
| Phase 7 | Complete frontend exploration, matching, FRP, and calendar interfaces. | Integrated user application. |
| Phase 8 | Add evidence reports and multi-format exports. | Reusable scientific deliverables. |
| Phase 9 | Complete validation, automated tests, documentation, and deployment. | Demonstrable and reproducible system. |

The phases can overlap where appropriate, but core data contracts and scientific definitions should be stabilized before adding complex frontend features.

---

## 10.12 Final Implementation Summary

The implementation architecture combines a React frontend, Python FastAPI backend, Pydantic schemas, SQLite persistence, and modular scientific processing.

| Component | Technology or design | Main responsibility |
| --- | --- | --- |
| Frontend | React, Vite, TypeScript | User interface and data visualization. |
| Backend | Python, FastAPI | API and workflow coordination. |
| Validation | Pydantic | Input and response validation. |
| Storage | SQLite and separate raw-file storage | Persistent observations and source preservation. |
| Ingestion | Product-specific adapters | Satellite product decoding. |
| Scientific modules | Python processing packages | QC, opportunity, matching, FRP, and aggregation. |
| Database access | Repository/data-access layer | Controlled persistent storage operations. |
| API contracts | Versioned REST API | Frontend/backend communication. |
| Testing | Pytest and frontend test tools | Software and scientific verification. |
| Deployment | Web application and backend service | Running the application. |
| Repository management | Git and GitHub | Version control and collaboration. |

The system should remain modular, traceable, and reproducible.

Most importantly, the software architecture must preserve the distinction between the original satellite data, normalized observations, candidate associations, derived measurements, and aggregated analytical products.

**The central engineering principle is to make every scientific operation independently testable, every result traceable to its inputs, and every application feature dependent on a well-defined backend contract.**

# 11. Results and Discussion

## 11.1 Introduction

This chapter presents the results obtained from implementing and evaluating the proposed MODIS–VIIRS harmonization framework.

The purpose is to determine how effectively the methodology addresses differences between MODIS and VIIRS active-fire observations and whether the proposed processing stages improve the interpretation of cross-sensor comparisons.

The chapter examines five major areas:

1. Experimental results.
2. Comparison with baseline methods.
3. Failure cases and limitations.
4. Regional differences.
5. Scientific interpretation.

The results must be based on experiments described in Chapter 8. Each result should be accompanied by the relevant dataset information, experimental configuration, evaluation metrics, and limitations.

An important distinction must be maintained between three types of results:

| Result category | Description | What it demonstrates |
| --- | --- | --- |
| Software implementation results | Successful execution of ingestion, processing, storage, matching, and export workflows. | Whether the software functions as intended. |
| Controlled or synthetic experiment results | Results obtained using synthetic observations or controlled fixtures. | Whether algorithms behave correctly under known test conditions. |
| Scientific experimental results | Results obtained using real satellite observations and suitable reference evidence. | How well the methodology performs under actual observation conditions. |

The first two categories demonstrate software and algorithm functionality. They do not independently establish scientific accuracy.

### 11.1.1 Main research questions

The discussion is organized around the following questions:

- Does footprint-aware matching provide more defensible candidate associations than baseline distance/time matching?
- Does many-to-many association preserve relationships that would be lost through one-to-one matching?
- Does the use of FRP observation operators improve sensor-aware measurement comparison?
- Does observation-opportunity information improve the interpretation of unmatched detections?
- How do common-grid resolution and regional conditions influence the resulting activity patterns?
- Under which conditions does the methodology perform reliably, and where does it fail?

### 11.1.2 Results-reporting principles

The following rules should be followed when preparing the final experimental results:

1. Report actual calculated values, not expected improvements.
2. Include sample sizes and units with every important metric.
3. Identify the product, collection, platform, and study period.
4. Distinguish observations, candidate relationships, and estimated physical fire events.
5. Report failed and ambiguous cases, not only successful examples.
6. Distinguish cross-sensor agreement from independently validated accuracy.
7. Explain any changes in sample size between baseline and proposed methods.
8. Report uncertainty and sensitivity alongside the main results.

---

## 11.2 Experimental Dataset and Processing Summary

Before presenting scientific results, describe the datasets used in the experiments.

### 11.2.1 Study-area summary

For each selected study area, report the geographical and environmental characteristics.

| Parameter | Study Area 1 | Study Area 2 | Study Area 3 |
| --- | --- | --- | --- |
| Geographical name | To be populated | To be populated | To be populated |
| Country | To be populated | To be populated | To be populated |
| Main land-cover type | To be populated | To be populated | To be populated |
| Fire environment | To be populated | To be populated | To be populated |
| Study period | To be populated | To be populated | To be populated |
| MODIS platforms | To be populated | To be populated | To be populated |
| VIIRS platforms | To be populated | To be populated | To be populated |
| Reference data | To be populated | To be populated | To be populated |

The purpose of this table is to demonstrate that the evaluation covers the geographical conditions relevant to the research questions.

### 11.2.2 Satellite dataset summary

The input dataset should be described separately for each sensor and platform.

| Parameter | MODIS | VIIRS |
| --- | --- | --- |
| Products | MOD14 / MYD14 | VNP14IMG / VJ114IMG / VJ214IMG |
| Collections | Actual collections used | Actual collections used |
| Platforms | Terra / Aqua | Suomi-NPP / NOAA-20 / NOAA-21 |
| Number of input files | To calculate | To calculate |
| Number of decoded observations | To calculate | To calculate |
| Number of valid observations | To calculate | To calculate |
| Number of excluded records | To calculate | To calculate |
| Total acquisition period | To populate | To populate |

The product identifiers and collections must reflect the actual files used. Do not combine product versions without documenting the reason and examining their implications.

### 11.2.3 Data-processing summary

Report how the original files were transformed into analysis-ready observations.

| Processing stage | Input | Output | Result |
| --- | --- | --- | --- |
| Ingestion | Original product files | Decoded records | To report |
| Preservation | Original files | Raw asset records and checksums | To report |
| Normalization | Decoded records | Common observation records | To report |
| Quality control | Normalized records | Valid, warning, invalid, or other documented statuses | To report |
| Opportunity analysis | Coverage and quality information | Opportunity states | To report |
| Matching | MODIS and VIIRS observations | Candidate relationships | To report |
| Measurement | Original FRP and operator inputs | Comparison results | To report |
| Aggregation | Native observations | Common-grid summaries | To report |

### 11.2.4 Dataset flow summary

A dataset-flow diagram should accompany the table.

```
             ORIGINAL DATA FILES
                     |
                     v
             DECODED RECORDS
                     |
                     v
          COMMON OBSERVATION SCHEMA
                     |
                     v
               QUALITY CONTROL
                     |
          +----------+----------+
          |                     |
          v                     v
     VALID RECORDS         EXCLUDED /
          |                FLAGGED RECORDS
          |
          v
     MATCHING AND
     OPPORTUNITY ANALYSIS
          |
          v
     FRP AND GRID ANALYSIS
          |
          v
     FINAL EXPERIMENT RESULTS
```

Include actual counts at the appropriate stages.

This helps readers understand how much of the original dataset contributed to each experiment.

---

## 11.3 Experimental Results

This section should report the results experiment by experiment, following the experimental design established in Chapter 8.

### 11.3.1 Result 1 — Data ingestion and quality control

**Objective:** Determine whether the selected MODIS and VIIRS files were successfully imported, decoded, preserved, and represented in the common observation schema.

Report:

- Number of files imported.
- Number of successfully decoded files.
- Number of files processed with warnings.
- Number of failed files.
- Number of observations extracted.
- Number of invalid records.
- Number of observations retained for analysis.
- Number of records with incomplete metadata.
- Number of records with usable footprint geometry.

Suggested results table:

| Metric | MODIS | VIIRS |
| --- | --- | --- |
| Input files | To calculate | To calculate |
| Successfully processed files | To calculate | To calculate |
| Failed files | To calculate | To calculate |
| Extracted observations | To calculate | To calculate |
| Valid observations | To calculate | To calculate |
| Invalid observations | To calculate | To calculate |
| Records with warnings | To calculate | To calculate |
| Records with footprint geometry | To calculate | To calculate |

**Discussion**

The results should establish whether the ingestion adapters correctly handle the selected products and whether important source metadata are preserved.

Differences in record counts should not automatically be interpreted as differences in fire activity. They may also arise from product coverage, acquisition schedules, sensor characteristics, quality filtering, or product structure.

Any failed or incomplete files should be discussed, particularly when they affect the subsequent matching or evaluation sample.

### 11.3.2 Result 2 — Individual sensor characterization

**Objective:** Describe the observations produced by each sensor before applying cross-sensor harmonization.

The following statistics should be calculated separately for MODIS and VIIRS:

| Metric | MODIS | VIIRS |
| --- | --- | --- |
| Total fire-pixel observations | To calculate | To calculate |
| Median FRP | To calculate | To calculate |
| Mean FRP | To calculate | To calculate |
| Maximum FRP | To calculate | To calculate |
| FRP standard deviation | To calculate | To calculate |
| Number of valid observations | To calculate | To calculate |
| Daytime observations | To calculate | To calculate |
| Nighttime observations | To calculate | To calculate |
| Number of acquisition periods | To calculate | To calculate |

The FRP statistics should be calculated using clearly defined units and inclusion criteria.

A histogram or box plot should show the distribution of FRP values for each sensor.

A geographical map should show the distribution of detections across the study area.

**Discussion**

Explain the differences observed between the sensors without assuming that one sensor is inherently more accurate simply because it reports more detections or higher FRP values.

Consider whether differences may be associated with:

- Native spatial resolution.
- Observation geometry.
- Detection sensitivity.
- Acquisition-time differences.
- Product algorithms.
- Quality filtering.
- Spatial distribution of fire activity.

The analysis should distinguish actual source-measurement differences from changes introduced by data selection or preprocessing.

### 11.3.3 Result 3 — Baseline distance/time matching

**Objective:** Establish the baseline number and characteristics of MODIS–VIIRS candidate associations.

Use the selected baseline configuration and report its exact settings.

Example configuration record:

| Parameter | Value |
| --- | --- |
| Spatial threshold | Actual value in km |
| Temporal threshold | Actual value in minutes |
| Distance calculation | Haversine |
| Temporal calculation | Absolute acquisition-time difference |
| Observation quality rule | Actual QC configuration |
| Processing run | Actual run identifier |

Report the matching results:

| Metric | Result |
| --- | --- |
| MODIS observations eligible for matching | To calculate |
| VIIRS observations eligible for matching | To calculate |
| Candidate relationships generated | To calculate |
| MODIS observations with no candidate | To calculate |
| VIIRS observations with no candidate | To calculate |
| MODIS observations with multiple candidates | To calculate |
| VIIRS observations with multiple candidates | To calculate |

Suggested visualizations:

- Histogram of centre-to-centre distances.
- Histogram of acquisition-time differences.
- Map showing candidate relationships.
- Bar chart showing matched and unmatched observation counts.

**Discussion**

Explain how the selected distance and temporal thresholds influence the candidate relationships.

Do not interpret every qualifying pair as a confirmed physical fire match.

The baseline is a spatial-temporal screening method. Its results must be evaluated against independent evidence before statements about matching accuracy can be made.

### 11.3.4 Result 4 — Footprint-aware matching

**Objective:** Evaluate how the use of actual or reliably derived pixel geometries changes the cross-sensor candidate relationships.

Report the availability and quality of pixel footprint geometries first.

| Geometry metric | MODIS | VIIRS |
| --- | --- | --- |
| Records with valid footprint geometry | To calculate | To calculate |
| Records with incomplete geometry | To calculate | To calculate |
| Records using fallback geometry | To calculate | To calculate |
| Invalid geometries | To calculate | To calculate |
| Median footprint area | To calculate | To calculate |

Then report:

| Matching output | Result |
| --- | --- |
| Spatially intersecting candidate pairs | To calculate |
| Candidate pairs with partial overlap | To calculate |
| Candidate pairs with no overlap but acceptable boundary distance | To calculate |
| Candidate pairs rejected by geometry criteria | To calculate |
| Candidate pairs without usable geometry | To calculate |

Useful metrics include:

- Intersection area.
- IoU.
- Smaller-footprint overlap.
- Boundary distance.
- Centre distance.
- Temporal difference.

**Discussion**

Compare footprint-aware results with the baseline.

Investigate cases where:

1. The baseline method identified a candidate but the footprints did not overlap.
2. The baseline method did not identify a candidate but the footprints overlapped.
3. Several smaller VIIRS footprints intersected one larger MODIS footprint.
4. A footprint was unavailable or required a fallback representation.

The analysis should determine whether the proposed geometry improves the quality of candidate relationships, rather than assuming that a larger or smaller number of associations is necessarily better.

### 11.3.5 Result 5 — Many-to-many association

**Objective:** Determine how candidate relationships are distributed across the two observation sets.

Represent the associations as a bipartite graph:

$G=(M,V,E)$

Where:

- $M$ represents MODIS observations.
- $V$ represents VIIRS observations.
- $E$ represents candidate relationships.

Report:

| Metric | Result |
| --- | --- |
| Total MODIS nodes | To calculate |
| Total VIIRS nodes | To calculate |
| Total candidate edges | To calculate |
| MODIS observations with degree zero | To calculate |
| MODIS observations with degree one | To calculate |
| MODIS observations with degree greater than one | To calculate |
| VIIRS observations with degree zero | To calculate |
| VIIRS observations with degree one | To calculate |
| VIIRS observations with degree greater than one | To calculate |
| Ambiguous connected components | To calculate |

**Discussion**

Explain how many-to-many association affects the interpretation of cross-sensor relationships.

Highlight cases in which one MODIS observation is related to multiple VIIRS observations or vice versa.

Compare these results with a one-to-one assignment used only as a benchmark.

The discussion should explain which relationships would have been lost through forced one-to-one assignment.

Do not interpret graph connectivity as proof of one physical fire event. It represents relationships generated by the configured spatial-temporal method.

### 11.3.6 Result 6 — FRP observation-operator comparison

**Objective:** Determine whether sensor-specific observation operators improve the comparability of the selected FRP datasets.

This experiment should distinguish the following conditions:

1. Original MODIS and VIIRS FRP.
2. Quality-controlled original FRP.
3. Pixel-level observation-operator comparison.
4. Grid-cell observation-operator comparison, where suitable.
5. Independent reference comparison, if available.

Suggested results table:

| Metric | Original comparison | Operator comparison |
| --- | --- | --- |
| Number of comparison units | To calculate | To calculate |
| Mean bias | To calculate | To calculate |
| MAE | To calculate | To calculate |
| RMSE | To calculate | To calculate |
| Correlation | To calculate | To calculate |
| Median relative difference | To calculate | To calculate |
| Confidence interval | To calculate | To calculate |

The comparison must use compatible observation units and clearly identify any differences in sample size.

Suggested visualizations:

- Original MODIS versus VIIRS FRP scatter plot.
- Operator-processed FRP scatter plot.
- One-to-one reference line.
- FRP distribution comparison.
- Error distribution before and after operator processing.
- Error variation by pixel area or viewing geometry.

**Discussion**

Interpret whether the operator changes the relationship between the sensor measurements.

Consider:

- Whether the bias changes.
- Whether the error distribution changes.
- Whether the result differs between day and night.
- Whether pixel area influences the results.
- Whether the improvements are consistent across platforms.
- Whether the sample size decreases because of operator input requirements.

An operator-processed value should not automatically be described as more accurate. Its reliability depends on the applicability of the published method, coefficient configuration, data quality, and independent validation.

Also distinguish FRP consistency from absolute FRP accuracy.

### 11.3.7 Result 7 — Observation-opportunity evaluation

**Objective:** Determine whether the opportunity layer improves the interpretation of unmatched satellite observations.

Report how the observation area and acquisition time were classified.

| Opportunity state | MODIS count | VIIRS count |
| --- | --- | --- |
| Detected | To calculate | To calculate |
| Valid no-detection | To calculate | To calculate |
| Cloud-obscured | To calculate | To calculate |
| Invalid quality | To calculate | To calculate |
| Not covered | To calculate | To calculate |
| Unknown | To calculate | To calculate |

Then report the cross-sensor disagreement categories:

| Comparison | Number of cases |
| --- | --- |
| Both sensors detected fire | To calculate |
| MODIS detected; VIIRS valid no-detection | To calculate |
| VIIRS detected; MODIS valid no-detection | To calculate |
| Other sensor cloud-obscured | To calculate |
| Other sensor outside coverage | To calculate |
| Opportunity unknown | To calculate |

**Discussion**

Explain how the interpretation of unmatched observations changes after accounting for observation opportunity.

For example, an unmatched MODIS detection may fall into three materially different categories:

- VIIRS validly observed the area but did not detect fire.
- VIIRS did not observe the area.
- VIIRS observation conditions were unsuitable for a meaningful comparison.

The report should quantify these categories using actual product-level coverage and quality evidence.

A detection-only CSV cannot independently establish the full set of non-detection and observation-opportunity states. Any opportunity results derived from such an input must be clearly qualified.

### 11.3.8 Result 8 — Common-grid activity analysis

**Objective:** Evaluate regional fire-activity patterns using a common geographical and temporal framework.

Report the results at each tested grid resolution.

| Metric | Fine grid | Initial grid | Coarse grid |
| --- | --- | --- | --- |
| Grid resolution | Actual value | Actual value | Actual value |
| Number of populated cells | To calculate | To calculate | To calculate |
| MODIS detection count | To calculate | To calculate | To calculate |
| VIIRS detection count | To calculate | To calculate | To calculate |
| MODIS valid-area fraction | To calculate | To calculate | To calculate |
| VIIRS valid-area fraction | To calculate | To calculate | To calculate |
| Mean grid-cell FRP | To calculate | To calculate | To calculate |
| Number of active periods | To calculate | To calculate | To calculate |

Results should also be examined over multiple temporal aggregation periods, such as daily, weekly, and monthly intervals.

**Discussion**

Explain whether the broad geographical activity patterns remain stable when the grid resolution changes.

Identify areas where aggregation causes:

- Several nearby observations to appear within one grid cell.
- A single observation footprint to intersect multiple grid cells.
- Localized activity to become less visible at coarser resolutions.
- Sensor differences to become more or less prominent.

Common-grid results must not be interpreted as new native-resolution measurements.

FRP summaries must also follow a documented temporal rule. Measurements from different overpasses should not be added as though they were simultaneous power measurements or treated as FRE.

---

## 11.4 Comparison with Baselines

### 11.4.1 Purpose

The comparison with baseline methods determines whether the proposed methodology offers measurable advantages over simpler alternatives.

The baseline methods should represent clearly defined reference configurations rather than arbitrary weak implementations.

The principal comparisons are:

1. Centre-distance matching versus footprint-aware matching.
2. One-to-one assignment versus many-to-many association.
3. Original FRP comparison versus observation-operator comparison.
4. Detection-only interpretation versus opportunity-aware interpretation.
5. Native observations versus common-grid aggregation.

### 11.4.2 Matching comparison

| Evaluation criterion | Baseline distance/time | Proposed footprint-aware method |
| --- | --- | --- |
| Spatial representation | Pixel centre | Pixel footprint |
| Temporal compatibility | Acquisition-time difference | Acquisition-time difference |
| Overlap information | Not directly represented | Calculated where geometry exists |
| Variable pixel footprint | Not directly represented | Considered through geometry |
| Many-to-many relationships | Retained if implemented in candidate logic | Explicit candidate graph |
| Main limitation | Point-based spatial approximation | Depends on reliable footprint geometry |

Report the actual values for:

- Precision.
- Recall.
- F1-score.
- Candidate coverage.
- Ambiguity rate.
- False association rate.

Where independent reference labels are not available, report descriptive matching statistics rather than claiming validated precision or recall.

### 11.4.3 Association comparison

| Criterion | One-to-one benchmark | Many-to-many approach |
| --- | --- | --- |
| Relationship structure | At most one assigned counterpart per observation | Multiple qualifying candidates retained |
| Ambiguous cases | May be forced into an assignment | Explicitly represented |
| Candidate information | Some qualifying relationships may be discarded | Qualifying relationships preserved |
| Physical event certainty | Not established | Not established |

The discussion should identify how many candidate edges and observations are affected by the assignment constraint.

### 11.4.4 FRP comparison

| Criterion | Original comparison | Operator-based comparison |
| --- | --- | --- |
| Input values | Source FRP | Source FRP plus operator inputs |
| Pixel-area sensitivity | Present in source retrieval | Represented through the operator |
| Detection limits | Implicit in the source algorithm | Explicitly represented by the selected operator |
| Cloud and valid-area treatment | Depends on filtering | Included where supported by the operator |
| Measurement interpretation | Native retrieval comparison | Sensor-aware comparison |
| Main limitation | Does not explicitly account for cross-sensor detection response | Depends on model applicability and assumptions |

The discussion should focus on measured changes in error and agreement statistics, not on whether adjusted values become numerically closer in every case.

### 11.4.5 Opportunity comparison

| Criterion | Detection-only analysis | Opportunity-aware analysis |
| --- | --- | --- |
| Fire detection | Available | Available |
| Valid non-detection | Not reliably identifiable from detection-only records | Identified where supporting product information exists |
| Cloud-obscured area | Usually unavailable | Classified where source information supports it |
| Outside coverage | Not reliably identifiable | Classified from coverage information |
| Unknown state | Often implicit | Explicitly represented |

The main benefit to evaluate is whether the second method provides a better-supported explanation of sensor disagreement.

### 11.4.6 Overall comparison table

| Scientific objective | Baseline | Proposed method | Evaluation measure |
| --- | --- | --- | --- |
| Candidate matching | Centre distance and time | Footprint and time | Precision, recall, geometry evidence |
| Observation relationships | One-to-one benchmark | Many-to-many graph | Retained associations and ambiguity |
| FRP comparison | Native FRP | Observation operators | Bias, MAE, RMSE |
| Detection disagreement | Unmatched observations | Opportunity-aware classification | Opportunity-state agreement |
| Regional activity | Native observation summaries | Common-grid analysis | Pattern stability and coverage |

---

## 11.5 Failure Cases and Limitations

### 11.5.1 Why failure-case analysis is necessary

A reliable scientific system must identify the circumstances in which its methods do not produce a defensible result.

Reporting only successful candidate relationships can create an incomplete picture of system performance.

Failure cases should therefore be classified, quantified, and illustrated with representative examples.

### 11.5.2 Spatial matching failures

Potential cases include:

**A. Nearby centres but non-overlapping footprints**

Two observations may be close according to their centre coordinates but have little or no actual footprint intersection.

This may produce false candidate relationships in a point-based baseline.

**B. Missing footprint geometry**

The original product may not provide sufficient geolocation information to construct reliable pixel boundaries.

A geometry-based match cannot be treated as fully footprint-aware in such cases.

**C. Invalid or distorted geometry**

Incorrect corner ordering, antimeridian crossing, invalid polygon construction, or projection errors may produce incorrect area and overlap calculations.

**D. Multiple nearby fires**

Several physical fires may occur inside or close to the same satellite footprints.

Spatial overlap alone may not distinguish their identity.

For each failure, record the affected observations, cause, impact on the result, and possible mitigation.

### 11.5.3 Temporal matching failures

Potential cases include:

- Fire activity changes between satellite acquisitions.
- The temporal threshold is too restrictive.
- The temporal threshold is too permissive.
- Acquisition times are interpreted incorrectly.
- Different time standards are mixed.
- File timestamps are mistakenly used instead of observation timestamps.

The discussion should examine whether temporally distant candidates are more likely to be misleading, especially for rapidly changing fires.

### 11.5.4 Detection-related failures

A fire may be detected by one sensor and not the other because of:

- Different detection limits.
- Pixel size and spatial sampling.
- Cloud or smoke obscuration.
- Background thermal conditions.
- Product algorithm differences.
- Observation timing.
- Quality-control filtering.

The system should distinguish a confirmed valid non-detection from an unknown or unavailable observation.

### 11.5.5 FRP-related failures

Potential cases include:

- Missing FRP values.
- Invalid or unsuitable quality information.
- Operator configuration not applicable to the selected product.
- Incorrect pixel-area inputs.
- Unsupported day/night conditions.
- Missing coverage information for grid-cell calculations.
- Large acquisition-time differences.
- Extreme FRP values influencing error statistics.
- Insufficient independent reference measurements.

An operator result should not be generated if the required inputs or supported coefficient configuration are unavailable.

### 11.5.6 Observation-opportunity failures

Opportunity classification can fail when:

- Only fire-detection CSV data are available.
- Complete swath coverage information is missing.
- Cloud masks are incomplete.
- The quality flags are not interpreted correctly.
- Outside-swath areas are confused with missing in-swath observations.
- Different products use different definitions of valid pixels.

In these cases, the appropriate state may be `UNKNOWN` rather than an invented valid-observation classification.

### 11.5.7 Common-grid failures

Potential cases include:

- Incorrect projection.
- Misaligned grid boundaries.
- Incorrect footprint-to-grid allocation.
- Duplicated observations across overlapping scans.
- Summing FRP from different acquisition times.
- Ignoring valid observed-area fractions.
- Selecting a grid size that hides important spatial differences.

The discussion should identify how these issues influence regional statistics.

### 11.5.8 Failure-case reporting table

| Failure ID | Failure type | Example | Effect on results | Handling |
| --- | --- | --- | --- | --- |
| F1 | Spatial | Close centres, no overlap | Incorrect baseline candidate | Evaluate footprints |
| F2 | Geometry | Invalid polygon | Incorrect overlap metric | Validate geometry |
| F3 | Temporal | Large acquisition gap | Misleading relationship | Apply documented time rule |
| F4 | Detection | Cloud-obscured area | Apparent disagreement | Use opportunity information |
| F5 | FRP | Unsupported operator inputs | Unreliable derived measurement | Reject operator calculation |
| F6 | Coverage | Missing swath data | Unknown opportunity | Preserve unknown state |
| F7 | Aggregation | Incorrect grid alignment | Misleading regional summary | Verify projection and grid |
| F8 | Provenance | Missing source identifier | Poor traceability | Enforce source references |

These are categories to investigate. The final results should identify which cases actually occurred in the experiments.

### 11.5.9 Failure-case interpretation

For every representative failure case, include:

1. A map or image of the observations.
2. The original MODIS and VIIRS records.
3. The matching configuration.
4. The calculated spatial and temporal metrics.
5. The reason for failure or uncertainty.
6. The effect on the experimental result.
7. The proposed mitigation.
8. Any remaining limitation.

This will make the discussion more scientifically useful than presenting a list of generic limitations.

---

## 11.6 Regional Differences

### 11.6.1 Purpose

The regional analysis examines whether the performance and behaviour of the proposed methodology vary across different geographical and environmental conditions.

A matching method may perform differently in agricultural regions, dense forests, grasslands, and areas with complex terrain.

Similarly, FRP comparison may vary according to fire characteristics, viewing geometry, and observation conditions.

Therefore, the system should not assume that one region's results represent global performance.

### 11.6.2 Regional comparison factors

| Factor | Possible influence |
| --- | --- |
| Land-cover type | Changes the background and spatial distribution of fire activity. |
| Fire size | Influences the number and spatial arrangement of detectable pixels. |
| Fire intensity | Influences FRP and detection sensitivity. |
| Vegetation structure | May affect thermal background and fire characteristics. |
| Cloud conditions | Affect valid observation opportunity. |
| Terrain | Can influence local conditions and observation geometry. |
| Viewing angle | Influences ground footprint and retrieval characteristics. |
| Seasonal conditions | Influence fire occurrence and the temporal distribution of observations. |
| Agricultural practices | Can produce fragmented and repeated burning patterns. |

These factors should be analysed when corresponding information is available.

### 11.6.3 Proposed regional comparison table

| Evaluation metric | Region A | Region B | Region C |
| --- | --- | --- | --- |
| Number of observations | To calculate | To calculate | To calculate |
| Baseline candidates | To calculate | To calculate | To calculate |
| Footprint-aware candidates | To calculate | To calculate | To calculate |
| Matching precision | To calculate | To calculate | To calculate |
| Matching recall | To calculate | To calculate | To calculate |
| Ambiguity rate | To calculate | To calculate | To calculate |
| FRP bias | To calculate | To calculate | To calculate |
| FRP MAE | To calculate | To calculate | To calculate |
| Valid observed-area fraction | To calculate | To calculate | To calculate |

The regions must use consistent experimental definitions wherever possible.

When their acquisition conditions or reference-data availability differ, those differences must be reported rather than hidden.

### 11.6.4 Regional interpretation

The discussion should answer:

**A. Do candidate-matching results vary between regions?**

Investigate whether spatial fragmentation, fire size, or geometry availability changes the matching results.

**B. Does FRP comparison differ between regions?**

Examine whether the FRP relationships vary with viewing angle, day/night conditions, fire characteristics, and detection limits.

**C. Does observation opportunity affect regions differently?**

Determine whether cloud, coverage, or quality conditions explain a different proportion of apparent sensor disagreements.

**D. Does grid resolution affect regional patterns?**

Investigate whether the same grid size is suitable for all study areas or whether the selected spatial scale changes the observed patterns.

### 11.6.5 Avoiding unsupported regional conclusions

Do not conclude that one region has more fires simply because it has more satellite detection records.

Detection counts can be affected by the number of observations, valid coverage, spatial resolution, product configuration, and detection sensitivity.

Regional comparisons should include valid observation opportunity and clearly defined time periods.

---

## 11.7 Scientific Interpretation

### 11.7.1 From numerical results to scientific conclusions

Scientific interpretation explains what the calculated results mean in the context of the research questions.

It should not simply repeat tables and charts.

For each main result, the discussion should connect:

1. The observed result.
2. The possible scientific explanation.
3. The supporting evidence.
4. Alternative explanations.
5. Limitations and uncertainty.
6. The implication for the proposed methodology.

### 11.7.2 Interpreting matching performance

If footprint-aware matching performs better than baseline matching under independent validation, discuss whether the improvement is associated with more realistic spatial geometry.

For example, investigate whether:

- Some baseline candidates had close centres but limited footprint overlap.
- Some footprint-overlapping observations were missed by the centre-distance approach.
- Swath-edge geometry influenced the relationships.
- Multiple smaller footprints intersected a larger footprint.

If the footprint-aware method does not improve the validation metrics, investigate whether the cause is incomplete geolocation, unsuitable geometric thresholds, or the limited contribution of footprint information in the selected dataset.

A negative result is scientifically useful when it identifies the conditions under which the added complexity does not provide a benefit.

### 11.7.3 Interpreting many-to-many associations

If many-to-many association retains additional candidate relationships, explain whether those relationships are supported by spatial-temporal evidence.

The discussion should distinguish:

- Additional valid candidate associations.
- Additional ambiguous relationships.
- Relationships that would have been incorrectly forced into one-to-one assignments.
- Candidate relationships that do not have enough evidence for further interpretation.

The existence of multiple candidates is not proof that several satellites observed one physical fire.

### 11.7.4 Interpreting FRP differences

Differences between the original MODIS and VIIRS FRP measurements should be examined in relation to:

- Sensor and instrument characteristics.
- Pixel footprint area.
- Viewing geometry.
- Detection limits.
- Day/night conditions.
- Acquisition-time difference.
- Quality flags.
- The selected observation-operator assumptions.

If operator processing changes the observed bias or error distribution, discuss whether the result is consistent with the sensor-specific response represented by the operator.

Do not claim that the physical fire intensity changed merely because the reported FRP values changed.

Similarly, do not claim that the operator has removed every sensor difference. Its applicability and uncertainty must remain part of the interpretation.

### 11.7.5 Interpreting observation opportunity

If opportunity-aware analysis explains some unmatched observations as cloud-obscured or outside coverage, discuss how this changes the interpretation of cross-sensor agreement.

A valid non-detection is different from an observation that could not meaningfully detect the surface.

This distinction is important because an apparent disagreement may reflect unequal observation opportunity rather than a direct difference in detection capability.

### 11.7.6 Interpreting common-grid results

The common-grid results should be interpreted as spatially and temporally aggregated summaries.

Discuss:

- Whether the broad activity patterns remain stable across grid resolutions.
- Whether aggregation hides smaller-scale differences.
- Whether valid observed-area fractions influence the regional comparisons.
- Whether the selected temporal intervals are appropriate for the study.
- Whether the resulting FRP summaries preserve a meaningful measurement interpretation.

A common grid improves the consistency of geographical comparison, but it does not make the original satellite measurements identical.

### 11.7.7 Agreement does not equal accuracy

This principle must appear explicitly in the final discussion.

Suppose MODIS and VIIRS report similar FRP values for a selected comparison.

This supports cross-sensor consistency under the selected conditions.

However, it does not independently prove that either value is the exact physical FRP of the fire.

Independent measurements, reference information, or a carefully validated physical model are necessary for stronger statements about absolute measurement accuracy.

### 11.7.8 Scientific contribution

The main contribution should be discussed in terms of what the evidence demonstrates.

Potential contribution areas include:

- More explicit representation of cross-sensor spatial relationships.
- Preservation of many-to-many observation associations.
- Separation of detection records from physical event interpretation.
- Recognition of observation opportunity during sensor comparison.
- Sensor-aware FRP comparison.
- Coverage-aware regional activity analysis.
- Traceable and reproducible processing.

Only those contributions supported by the completed implementation and experiments should be presented as demonstrated results.

Other capabilities should be described as proposed methods or future work.

---

## 11.8 Discussion of Research Questions

The final discussion should directly answer the questions introduced in the methodology.

| Research question | Evidence required | Final answer |
| --- | --- | --- |
| Does footprint-aware matching improve candidate relationships? | Independent matching validation and baseline comparison. | To be determined from results. |
| Does many-to-many association preserve useful relationships? | Candidate graph and reference-supported association analysis. | To be determined from results. |
| Do observation operators improve FRP comparison? | Original versus operator-based FRP evaluation. | To be determined from results. |
| Does opportunity information improve disagreement interpretation? | Opportunity-state classification and validation. | To be determined from results. |
| Are common-grid summaries stable? | Grid-resolution and temporal sensitivity experiments. | To be determined from results. |
| Are results consistent across regions? | Regional comparisons under documented conditions. | To be determined from results. |
| Is the methodology reproducible? | Independent rerun and processing manifests. | To be determined from results. |

The final answers should refer to actual tables, figures, and statistical results from the experiments.

Where the evidence is insufficient, use wording such as:

- "The results suggest..."
- "The observed relationship is consistent with..."
- "The available sample does not establish..."
- "Further validation is required..."
- "The result is sensitive to..."

Avoid presenting uncertain interpretations as established scientific conclusions.

---

## 11.9 Recommended Figures and Tables

The chapter should use figures to reveal patterns and tables to report quantitative evidence.

### 11.9.1 Essential figures

| Figure | Content | Scientific purpose |
| --- | --- | --- |
| Figure 11.1 | Study-area map | Show geographical coverage. |
| Figure 11.2 | MODIS and VIIRS detection distribution | Show the native observation patterns. |
| Figure 11.3 | Baseline matching results | Show centre-distance relationships. |
| Figure 11.4 | Footprint-aware matching example | Show actual pixel overlap. |
| Figure 11.5 | Many-to-many association graph | Show candidate relationship structure. |
| Figure 11.6 | Original FRP comparison scatter plot | Establish the native measurement relationship. |
| Figure 11.7 | Operator-processed FRP comparison | Show the effect of the selected operator. |
| Figure 11.8 | Observation-opportunity map | Show coverage and valid-observation states. |
| Figure 11.9 | Common-grid activity map | Show regional activity summaries. |
| Figure 11.10 | Sensitivity-analysis heatmap | Show parameter dependence. |
| Figure 11.11 | Failure-case examples | Show limitations and difficult conditions. |
| Figure 11.12 | Regional comparison chart | Compare results across study areas. |

Use actual experiment outputs for all figures.

### 11.9.2 Essential tables

Recommended tables include:

- Study-area and dataset summary.
- Ingestion and QC statistics.
- Individual sensor characterization.
- Baseline versus footprint-aware matching.
- Many-to-many relationship statistics.
- Original versus operator-processed FRP.
- Opportunity-state classification.
- Common-grid sensitivity.
- Failure-case summary.
- Regional evaluation.
- Final research-question answers.

### 11.9.3 Figure-caption requirements

Every figure should identify:

- Study area.
- Observation period.
- Satellite product and platform.
- Processing method.
- Spatial and temporal configuration.
- Measurement unit.
- Reference data, if used.
- Important limitations.

A figure should be interpretable without requiring the reader to search through several earlier paragraphs.

---

## 11.10 Results Interpretation Template

The following structure should be used when writing the final interpretation of each experiment.

### Experiment identification

- Experiment ID:
- Research question:
- Study area:
- Observation period:
- Products:
- Processing configuration:

### Reported results

- Number of input observations:
- Number of eligible observations:
- Main measured result:
- Baseline result:
- Proposed-method result:
- Difference between methods:
- Uncertainty or confidence interval:

### Scientific interpretation

**1. What did the experiment demonstrate?**

Describe the actual measured outcome.

**2. Why might this result have occurred?**

Discuss sensor characteristics, observation geometry, acquisition timing, quality, and method assumptions.

**3. What evidence supports the explanation?**

Refer to source measurements, matching evidence, reference observations, and validation statistics.

**4. What alternative explanation is possible?**

Consider sample selection, incomplete coverage, geometry limitations, and other confounding factors.

**5. What remains uncertain?**

Identify missing evidence and limitations.

**6. What does the result imply for the research question?**

State whether the hypothesis was supported, not supported, or could not be evaluated adequately.

This template should be repeated for the main experiments rather than writing one unsupported overall conclusion.

---

## 11.11 Overall Results Summary

At the end of the chapter, consolidate the measured outcomes.

| Research component | Baseline outcome | Proposed-method outcome | Main conclusion |
| --- | --- | --- | --- |
| Data processing | To populate | To populate | To determine |
| Matching | To populate | To populate | To determine |
| Many-to-many association | To populate | To populate | To determine |
| FRP comparison | To populate | To populate | To determine |
| Observation opportunity | To populate | To populate | To determine |
| Common-grid analysis | To populate | To populate | To determine |
| Regional analysis | To populate | To populate | To determine |
| Reproducibility | To populate | To populate | To determine |

The final conclusion should summarize both the improvements and the conditions under which the proposed method remains limited.

---

## 11.12 Final Discussion Summary

The results and discussion chapter is the evidence-based evaluation of the entire project.

Its purpose is to establish whether the proposed framework provides a more defensible way to compare MODIS and VIIRS active-fire observations.

The discussion must answer five central questions:

1. **Matching:** Are cross-sensor candidate relationships more spatially and temporally meaningful?
2. **Measurement:** Are FRP comparisons more appropriately adjusted for sensor-specific observation characteristics?
3. **Opportunity:** Can the system distinguish actual valid non-detections from missing or unsuitable observations?
4. **Generalisability:** Do the results remain useful across different geographical and observation conditions?
5. **Reliability:** Can the results be independently evaluated and reproduced?

The chapter should not attempt to demonstrate success by making all MODIS and VIIRS outputs appear identical.

Instead, it should demonstrate whether the proposed methodology explains their similarities and differences more rigorously.

**The central scientific contribution must be supported by measured evidence: a more transparent, observation-aware, and reproducible comparison of satellite active-fire products.**

# 12. Limitations, Risks and Future Work

## 12.1 Introduction

The proposed MODIS–VIIRS harmonization framework aims to improve the comparability and interpretation of satellite active-fire observations.

Although the methodology introduces footprint-aware matching, many-to-many association, FRP observation operators, observation-opportunity analysis, and common-grid aggregation, several limitations remain.

These limitations arise from three main sources:

1. **Satellite-data limitations:** Limitations associated with the original sensors, products, observation conditions, and data availability.
2. **Algorithmic limitations:** Limitations introduced by the matching, measurement, classification, and aggregation methods.
3. **Scientific uncertainty:** Uncertainty associated with interpreting satellite observations and comparing them against physical fire activity.

The project also has opportunities for further development through multi-region evaluation, additional satellite integration, and carefully selected machine-learning techniques.

### 12.1.1 Scope of this chapter

This chapter discusses six areas:

- Data limitations.
- Algorithmic limitations.
- Scientific uncertainty.
- Multi-region generalization.
- Sentinel integration.
- Machine-learning and deep-learning extensions.

It also identifies implementation risks and proposes a staged future-development roadmap.

### 12.1.2 Fundamental principle

The objective of future development is not simply to add more features or increase the number of datasets.

It is to make the framework more reliable, scientifically defensible, explainable, and applicable across different geographical and observation conditions.

---

## 12.2 Data Limitations

### 12.2.1 Different native spatial resolutions

MODIS and VIIRS have different spatial sampling characteristics.

The MODIS active-fire product has a nominal spatial resolution of approximately 1 km, while the VIIRS 375 m active-fire product provides finer spatial sampling.

However, nominal resolution does not mean that every observation represents a perfectly square pixel of exactly that size.

Actual ground footprints vary with viewing geometry and scan position.

This creates several challenges:

- A large MODIS footprint may contain multiple smaller VIIRS footprints.
- Different pixels may represent different portions of the same fire.
- Pixel footprints become larger or more distorted away from nadir.
- Pixel centres may not adequately represent their actual geographical coverage.
- One-to-one matching may incorrectly discard valid spatial relationships.

**Impact on the project:** A direct comparison of latitude and longitude coordinates may misrepresent the spatial relationship between MODIS and VIIRS observations.

**Mitigation:**

- Preserve native pixel geolocation.
- Use actual pixel boundaries where available.
- Perform footprint-aware spatial comparison.
- Record geometry availability and quality.
- Evaluate matching at multiple spatial thresholds.

### 12.2.2 Temporal sampling limitations

Satellites observe the same geographical region at different times.

MODIS and VIIRS do not necessarily acquire observations simultaneously, and fire intensity can change between overpasses.

This creates temporal uncertainty.

For example:

```
10:00 AM                 10:18 AM
   |                         |
   v                         v
MODIS observes          VIIRS observes
   |                         |
   v                         v
Fire condition A       Fire condition B
```

Even if both satellites observe the same physical fire, its radiative output may have changed between the two acquisitions.

Additional limitations include:

- Fire ignition after one satellite's observation.
- Fire extinction before the next observation.
- Different local observation times.
- Missing acquisitions.
- Inconsistent temporal coverage.
- Temporal aggregation that combines observations from different fire conditions.

**Impact on the project:** A difference in FRP may reflect actual fire evolution rather than only sensor-related measurement differences.

**Mitigation:**

- Use acquisition timestamps rather than file-download timestamps.
- Store timestamps consistently in UTC.
- Calculate actual temporal differences.
- Test multiple temporal windows.
- Separate day and night comparisons.
- Avoid treating non-simultaneous FRP measurements as identical physical states.

### 12.2.3 Cloud and smoke interference

Cloud and smoke can prevent satellites from observing the thermal characteristics of a fire.

The MODIS Active Fire Product User's Guide explains that fires may remain undetected because they are too small, too cool, obscured by clouds or heavy smoke, or hidden beneath tree canopies.

It also explains that the MODIS fire-product cloud mask can miss thin cirrus and cloud edges and may incorrectly classify some snow and desert surfaces as cloud [1].

This creates an important limitation for the observation-opportunity module.

A cloud mask supplied by a product should not automatically be treated as perfect ground truth for atmospheric visibility.

**Impact on the project:**

- Some fire observations may be missing.
- A sensor may appear to disagree with another sensor.
- Observation opportunity may be misclassified.
- Detection statistics may be biased.

**Mitigation:**

- Preserve original quality flags.
- Use product-specific cloud and quality interpretation.
- Distinguish cloud-obscured, valid, invalid, and unknown states.
- Evaluate cloud-related classifications where independent information exists.
- Avoid interpreting a missing detection as a confirmed non-detection.

### 12.2.4 Limitations of detection-only datasets

FIRMS CSV files are useful for quickly accessing active-fire detections.

However, a detection-only dataset does not necessarily contain all the information required to reconstruct the complete satellite observation.

For example, the absence of a fire-detection row does not establish whether:

- The area was outside the satellite swath.
- The area was cloud-obscured.
- The pixel was invalid.
- The pixel was validly observed without detecting fire.
- The information was unavailable.

A complete observation-opportunity analysis therefore requires appropriate product-level coverage, quality, and geolocation information.

**Impact on the project:** Using only detection points can result in incorrect interpretation of cross-sensor disagreement.

**Mitigation:**

- Use full Level-2 granules when performing opportunity analysis.
- Retain FIRMS CSV as a quick inspection or supplementary input.
- Store source coverage separately from active-fire detections.
- Mark opportunity as unknown when supporting information is unavailable.

### 12.2.5 Product and collection differences

Satellite products are updated over time.

Different product collections may contain changes in:

- Retrieval algorithms.
- Quality flags.
- Geolocation information.
- Product structure.
- Calibration or processing.
- Available metadata.

Mixing incompatible collections without documenting their differences can introduce additional uncertainty.

For example, a change in detection counts between two periods may be caused partly by a product-version change rather than by actual fire activity.

**Mitigation:**

- Record the product identifier and collection for every observation.
- Prefer consistent collections within a controlled experiment.
- Document any transition between product versions.
- Evaluate changes caused by product-version differences.
- Preserve original product metadata.

### 12.2.6 Data availability and continuity

Long-term satellite studies can be affected by differences in platform availability, archive completeness, and data-delivery arrangements.

The project must consider:

- Historical data availability.
- Instrument outages.
- Missing granules.
- Differences between platforms.
- Product-generation changes.
- Near-real-time versus standard products.
- Data access and redistribution conditions.

The S-NPP, NOAA-20, and NOAA-21 VIIRS records should retain their platform identity rather than being treated as one completely interchangeable data source.

**Mitigation:**

- Maintain a platform-specific ingestion pipeline.
- Record missing temporal periods.
- Preserve product and platform information.
- Check data availability before defining an experimental period.
- Use a consistent product-version policy.

### 12.2.7 Data-format and decoding limitations

Satellite datasets may use different file formats and internal data structures.

For example:

- MODIS Level-2 files may use HDF-EOS2/HDF4 structures.
- VIIRS products may use HDF-EOS5/HDF5 structures.
- FIRMS provides tabular detection exports.
- Other satellite sources may use NetCDF, SAFE, GeoTIFF, or other formats.

A single file-reading library cannot be assumed to support every format.

**Impact on the project:**

- Some files may not be decoded correctly.
- Important source metadata may be missed.
- Quality fields may be interpreted incorrectly.
- Pixel geometries may be reconstructed using incomplete information.

**Mitigation:**

- Develop source-specific ingestion adapters.
- Verify the actual file format before selecting a reader.
- Maintain decoder tests using representative source files.
- Compare extracted records against product documentation.
- Record decoder versions and warnings.

### 12.2.8 Summary of data limitations

| Limitation | Main impact | Proposed mitigation |
| --- | --- | --- |
| Different spatial resolutions | Difficult pixel comparison | Footprint-aware analysis |
| Different acquisition times | Fire conditions may change | Temporal compatibility analysis |
| Cloud and smoke | Missing detections | Product-aware opportunity classification |
| Detection-only datasets | Incomplete coverage information | Full product-level ingestion |
| Different collections | Inconsistent source measurements | Product-version control |
| Platform availability | Incomplete temporal records | Platform-specific provenance |
| File-format differences | Decoding and metadata errors | Source-specific adapters |

---

## 12.3 Algorithmic Limitations

### 12.3.1 Limitations of baseline distance/time matching

The baseline approach uses spatial distance and acquisition-time difference to identify candidate observation relationships.

It is useful as a reference method, but it has several limitations.

**A. Point-based spatial representation**

The method primarily compares observation-centre coordinates rather than the full pixel footprint.

**B. Threshold dependency**

The number of candidate relationships changes according to the selected spatial and temporal thresholds.

**C. Nearby independent fires**

Two different physical fires may occur close together and produce a candidate association.

**D. Fire evolution**

A fire may move or change substantially between satellite observations.

**E. Unequal footprints**

The method does not directly account for differences in footprint size or shape.

**Future improvement:**

The baseline should remain available as a benchmark, while footprint-aware matching is developed and evaluated independently.

### 12.3.2 Limitations of footprint-aware matching

Footprint-aware matching improves spatial representation, but it does not solve every matching problem.

Potential limitations include:

- Incomplete pixel-boundary information.
- Approximation of pixel geometry.
- Geolocation uncertainty.
- Distorted footprints at larger viewing angles.
- Invalid polygons.
- Projection-related area errors.
- Partial footprint overlap without actual fire overlap.

For example, two observation footprints may overlap even if the active-fire portions of the pixels correspond to different locations within those footprints.

This is an important limitation because a footprint is the area represented by a pixel, not an exact map of where the fire exists inside that pixel.

**Mitigation:**

- Use original geolocation information.
- Record footprint provenance.
- Evaluate centroid distance and multiple overlap metrics.
- Test geometry sensitivity.
- Use independent reference fire information where available.

### 12.3.3 Limitations of many-to-many association

Many-to-many association prevents the loss of qualifying candidate relationships through forced one-to-one assignment.

However, it introduces another challenge: ambiguity.

A single observation may be associated with several observations from the other sensor.

For example:

```
          MODIS             VIIRS

            M1 ------------- V1
             \               /
              \------------- V2
```

The candidate graph identifies possible relationships, but it does not determine whether V1 and V2 represent:

- Two portions of one physical fire.
- Two separate fires.
- Different observations of changing fire activity.
- Spatially related but physically different thermal anomalies.

**Mitigation:**

- Preserve the complete candidate graph.
- Introduce a separate physical-event inference module.
- Validate event groupings independently.
- Avoid describing candidate groups as confirmed fire events.

### 12.3.4 Limitations of FRP observation operators

The observation-operator methodology provides a more physically informed way of comparing sensor measurements.

However, its reliability depends on:

- Correct product identification.
- Correct pixel area.
- Applicable coefficients.
- Appropriate day/night classification.
- Availability of valid and missing-area information.
- Correct implementation of the equations.
- Validity of the underlying assumptions.

An observation operator does not automatically reconstruct the true physical FRP of an undetected fire.

It represents a sensor-specific observation response under the assumptions of the operator.

The published MODIS–VIIRS observation-operator work should therefore be reproduced and tested for the exact products and configurations used by our framework before being applied to additional sensors or collections.

**Mitigation:**

- Preserve original FRP.
- Implement the published method separately.
- Verify its equations and coefficients.
- Test documented examples.
- Record unsupported product configurations.
- Evaluate uncertainty and applicability.

### 12.3.5 Limitations of common-grid aggregation

A common grid simplifies geographical comparison, but aggregation can hide important details.

For example:

- Multiple small fires may become one aggregated active grid cell.
- A large pixel may contribute to multiple grid cells.
- Coarse grids may hide spatial differences.
- Fine grids may be inadequately supported by the available observation footprints.
- Aggregation can change FRP statistics.

Furthermore, an FRP sum across observations acquired at different times should not be interpreted as one simultaneous power measurement.

**Mitigation:**

- Retain native observations.
- Document grid resolution and alignment.
- Separate acquisition periods.
- Use consistent area-weighting rules.
- Preserve valid observed-area fractions.
- Compare several grid resolutions.

### 12.3.6 Limitations of opportunity classification

The observation-opportunity layer depends on the information available in the original product.

Cloud, missing data, valid observations, and outside-swath conditions may not always be distinguishable using detection-only inputs.

Even a product-specific cloud classification may have limitations.

For example, the MODIS fire-product guide notes that its cloud classification is designed for active-fire detection and may not be suitable as a general-purpose cloud mask [1].

**Mitigation:**

- Preserve native QA information.
- Use appropriate supporting coverage and atmospheric datasets.
- Make unknown states explicit.
- Do not create opportunity labels without supporting evidence.

### 12.3.7 Summary of algorithmic limitations

| Algorithm | Limitation | Future improvement |
| --- | --- | --- |
| Distance/time matching | Point-based approximation | Pixel-footprint geometry |
| Footprint matching | Geometry may be incomplete | Better geolocation and validation |
| Many-to-many association | Ambiguous relationships | Independent event inference |
| FRP operator | Product-specific applicability | Verified implementation and validation |
| Common-grid analysis | Loss of spatial detail | Multi-scale analysis |
| Opportunity classification | Depends on available QA and coverage | Additional observation metadata |

---

## 12.4 Scientific Uncertainty

### 12.4.1 Why scientific uncertainty cannot be eliminated completely

Satellite observations are indirect measurements of physical processes.

The value reported by an active-fire algorithm depends on the instrument, observation geometry, atmospheric conditions, pixel characteristics, retrieval algorithm, and acquisition time.

Consequently, even a technically correct processing pipeline cannot eliminate all uncertainty associated with the underlying satellite measurements.

The objective should be to identify, quantify where possible, and report uncertainty rather than attempting to hide it.

### 12.4.2 Geolocation uncertainty

The exact geographical location and shape of a satellite pixel may contain errors.

These can affect:

- Centroid-distance calculations.
- Pixel-footprint intersections.
- Common-grid assignment.
- Candidate matching.
- Regional summaries.

**Future work:**

Investigate geolocation uncertainty and test how changes in the pixel geometry affect candidate relationships.

### 12.4.3 Temporal uncertainty

MODIS and VIIRS observations may be acquired at different times.

The fire may grow, weaken, spread, or disappear between observations.

Therefore, the difference between two FRP values may contain both sensor-related effects and real temporal variation.

**Future work:**

- Record exact acquisition times.
- Examine fire evolution where repeated observations exist.
- Test multiple temporal windows.
- Separate simultaneous or near-coincident cases from wider temporal comparisons.

### 12.4.4 Detection uncertainty

A fire-pixel detection is an algorithmic classification rather than a direct confirmation of every physical fire within the footprint.

Small fires, obscured fires, or fires against difficult thermal backgrounds may not be detected.

Conversely, some thermal anomalies may not represent the type of wildfire activity being investigated.

**Future work:**

Use suitable reference data, preserve source confidence information, and report the limitations of detection-based conclusions.

### 12.4.5 Measurement uncertainty

FRP estimates may be influenced by:

- Instrument calibration.
- Background thermal conditions.
- Atmospheric attenuation.
- Pixel area.
- Viewing geometry.
- Sub-pixel fire characteristics.
- Retrieval algorithm assumptions.

When observation operators are applied, uncertainty may also arise from their coefficients, formulation, and applicability to the selected products.

### 12.4.6 Reference-data uncertainty

Independent reference datasets also contain uncertainty.

A high-resolution optical image may be excellent for understanding fire-perimeter changes but may not provide instantaneous thermal FRP.

An airborne thermal image may offer more direct fire information but may differ in acquisition time and coverage.

Therefore, the reference must be suitable for the specific evaluation question.

### 12.4.7 Uncertainty budget

A proposed uncertainty framework is:

| Uncertainty category | Main source | Assessment approach |
| --- | --- | --- |
| Spatial | Geolocation and footprint construction | Geometry sensitivity and reference comparison |
| Temporal | Different acquisition times | Time-window sensitivity |
| Detection | Sensor detection limits | Reference-based detection evaluation |
| Measurement | FRP retrieval differences | Operator analysis and reference FRP |
| Atmospheric | Cloud and smoke | Quality and atmospheric information |
| Algorithmic | Thresholds and processing assumptions | Sensitivity and ablation studies |
| Aggregation | Grid resolution and spatial weighting | Multi-scale comparison |
| Reference | Incomplete or imperfect validation data | Reference-quality classification |

### 12.4.8 Communicating uncertainty

The application should avoid presenting a single unexplained confidence score.

Instead, it should communicate identifiable uncertainty sources.

For example:

- High-quality source coordinates, but incomplete footprint boundary data.
- Strong spatial overlap, but a relatively large time difference.
- Valid fire detections, but incomplete observation-opportunity information.
- Operator-processed FRP, but no independent radiometric reference.

This is more useful than assigning arbitrary labels such as 90% confidence without calibration.

---

## 12.5 Multi-Region Generalization

### 12.5.1 Why multi-region testing is necessary

A methodology that performs well in one geographical region may not produce equally reliable results elsewhere.

Different regions contain different:

- Vegetation types.
- Fire regimes.
- Land-surface backgrounds.
- Atmospheric conditions.
- Terrain.
- Agricultural practices.
- Cloud conditions.
- Seasonal fire patterns.

These differences may influence satellite detection, FRP retrieval, footprint matching, and observation opportunity.

Recent research reviews of machine learning and wildfire monitoring also identify cross-ecosystem transferability and geographically representative datasets as important challenges.

### 12.5.2 Potential regional differences

| Environment | Possible methodological challenge |
| --- | --- |
| Agricultural landscapes | Small and fragmented burns. |
| Dense forests | Canopy obstruction and smoke. |
| Grasslands and savannas | Spatially extensive fire activity. |
| Mountainous terrain | Complex background and geographical conditions. |
| Dry shrublands | Highly variable thermal backgrounds. |
| Tropical regions | Cloud, humidity, and limited reference coverage. |

These are research considerations, not assumptions that a specific region will necessarily produce a particular algorithmic outcome.

### 12.5.3 Regional validation strategy

The framework should be evaluated in stages.

**Stage 1 — Single-region pilot**

Develop the processing workflow in a region with accessible MODIS, VIIRS, and suitable reference data.

**Stage 2 — Contrasting region**

Apply the same methodology to an environment with different land-cover and fire characteristics.

**Stage 3 — Multi-region comparison**

Compare matching performance, FRP relationships, and observation opportunity across the selected regions.

**Stage 4 — Generalization assessment**

Identify which method parameters remain stable and which require regional adjustment.

### 12.5.4 Geographic holdout testing

When evaluating future machine-learning methods or selecting matching configurations, do not rely only on randomly dividing individual observations.

Observations from the same fire, granule, or geographical area may be highly related.

A more defensible strategy is to hold out entire:

- Geographic regions.
- Acquisition periods.
- Fire events.
- Granules.
- Seasonal groups.

This helps determine whether the methodology generalizes to conditions not used during development.

### 12.5.5 Avoiding global claims

Results from one or two study areas should not be described as globally validated.

The final paper should clearly identify:

- Regions tested.
- Environmental conditions represented.
- Product versions used.
- Reference-data availability.
- Conditions not covered by the experiments.

A multi-region framework can provide stronger evidence of generalization, but it does not guarantee universal applicability.

---

## 12.6 Sentinel Integration

### 12.6.1 Why add Sentinel data?

Integrating suitable Sentinel satellite observations can improve the broader analytical capabilities of the framework.

However, different Sentinel instruments provide different types of information.

The most important distinction is:

- Sentinel-3 SLSTR provides thermal observations and an operational Level-2 Fire Radiative Power product.
- Sentinel-2 MSI provides higher-spatial-resolution optical imagery useful for fire context, perimeter mapping, and burned-area investigation.

They should not be treated as interchangeable sensors.

The preferred integration strategy is to use Sentinel-3 for additional thermal active-fire and FRP comparison, and Sentinel-2 for complementary spatial and post-fire information.

### 12.6.2 A. Sentinel-3 — Thermal active-fire integration

**Instrument:** Sea and Land Surface Temperature Radiometer (SLSTR).

Sentinel-3 SLSTR provides nine spectral bands and includes two dedicated fire channels. ESA lists its Level-2 Fire Radiative Power product as an approximately 1 km product [3][4].

This makes Sentinel-3 a particularly relevant extension to MODIS–VIIRS harmonization because it supplies additional thermal fire information.

#### Potential applications

- Additional FRP observations.
- Cross-sensor measurement comparison.
- Investigation of regional fire activity.
- Complementary thermal observation coverage.
- Evaluation of observation-operator applicability to an additional sensor.

#### Scientific challenges

Sentinel-3 SLSTR has its own:

- Instrument characteristics.
- Viewing geometry.
- Spatial resolution.
- Fire-detection and FRP retrieval algorithms.
- Quality flags.
- Missing-observation conditions.
- Acquisition times.

Its nadir and oblique viewing configurations must also be considered during spatial analysis.

The SLSTR FRP product should not be assumed to use the same algorithm, detection thresholds, or uncertainty model as MODIS and VIIRS.

#### Proposed integration workflow

```
          MODIS DATA
               |
               |
          VIIRS DATA
               |
               |
      SENTINEL-3 SLSTR
               |
               v
      SENSOR-SPECIFIC
      INGESTION ADAPTERS
               |
               v
      COMMON OBSERVATION
           SCHEMA
               |
               v
      QUALITY AND OPPORTUNITY
           ANALYSIS
               |
               v
      THREE-SENSOR COMPARISON
               |
               v
      FRP AND SPATIAL ANALYSIS
```

#### Future experiments

1. Compare Sentinel-3 FRP with MODIS and VIIRS over suitable coincident observations.
2. Evaluate acquisition-time differences.
3. Compare pixel footprints and viewing geometry.
4. Investigate the availability of supporting observation-opportunity information.
5. Evaluate whether the existing observation-operator methodology can be extended to SLSTR.

The last experiment requires new scientific work. MODIS and VIIRS observation-operator coefficients must not be reused for Sentinel-3 without appropriate derivation and validation.

#### Sentinel-3 platform continuity

ESA's Sentinel-3 mission information lists Sentinel-3A, Sentinel-3B, and Sentinel-3C, with Sentinel-3C launched on September 15, 2026 [3].

The availability, calibration status, operational product maturity, and suitability of Sentinel-3C FRP products should be verified before incorporating them into an experiment.

A launch does not by itself establish that every scientific product is already operationally available.

### 12.6.3 B. Sentinel-2 — High-resolution optical integration

**Instrument:** MultiSpectral Instrument (MSI).

Sentinel-2 MSI provides 13 spectral bands with spatial resolutions of:

- 10 m.
- 20 m.
- 60 m.

Its spectral coverage extends from visible wavelengths into the shortwave infrared [5].

This makes Sentinel-2 useful for detailed geographical context and fire-related surface-change analysis.

However, Sentinel-2 MSI is not a thermal infrared fire-radiative-power instrument.

It should therefore not be treated as a direct replacement for MODIS or VIIRS FRP measurements.

#### Potential applications

**1. Fire-perimeter investigation**

Higher-resolution optical imagery can help examine the spatial context of a selected fire.

**2. Burned-area mapping**

Images acquired after a fire may provide evidence of burn scars and changes in surface reflectance.

**3. Reference support**

Sentinel-2 may provide spatial information for investigating selected MODIS–VIIRS candidate relationships.

**4. Land-cover characterization**

The imagery can help describe the environment surrounding fire observations.

**5. Fire-related change detection**

Multitemporal imagery can help examine vegetation and surface changes before and after fire activity.

#### Important limitations

- Optical observations are affected by cloud cover.
- An acquisition may not coincide with the MODIS or VIIRS overpass.
- Optical reflectance is not equivalent to instantaneous thermal FRP.
- Burned-area evidence does not automatically establish active fire at the original acquisition time.
- Revisit frequency and image availability may limit the number of usable validation cases.

ESA lists a five-day equatorial revisit for the two-satellite Sentinel-2A/B constellation and 10 m, 20 m, and 60 m MSI resolutions. The current mission information also lists Sentinel-2C, launched in September 2024 [5].

### 12.6.4 Sentinel-2 and Sentinel-3 comparison

| Feature | Sentinel-2 MSI | Sentinel-3 SLSTR |
| --- | --- | --- |
| Primary measurement | Optical reflectance | Thermal and other spectral measurements |
| Active-fire role | Indirect context and supporting analysis | Dedicated active-fire/FRP product |
| Spatial resolution | 10, 20, 60 m | Level-2 FRP product approximately 1 km |
| FRP measurement | No direct MSI FRP product equivalent | SLSTR FRP product available |
| Fire perimeter | Useful supporting information | Coarser spatial representation |
| Burned-area analysis | Useful | Supporting contextual information |
| MODIS–VIIRS role | Reference and context | Additional thermal sensor comparison |

The distinction between the two Sentinel instruments is essential for designing the correct processing pipeline.

### 12.6.5 Proposed staged Sentinel integration

**Phase 1 — Sentinel-3 SLSTR**

Prioritize Sentinel-3 for an additional thermal active-fire comparison because it supplies an FRP product.

**Phase 2 — Sentinel-2 MSI**

Add Sentinel-2 for higher-resolution geographical context and selected fire-perimeter or burned-area reference studies.

**Phase 3 — Multi-sensor analysis**

Investigate whether the combined thermal and optical information improves the interpretation of selected fire observations.

**Phase 4 — Generalized sensor framework**

Extend the common observation schema and matching architecture to support additional sensor-specific products.

The framework must preserve sensor-specific characteristics rather than forcing all products into a false assumption of equivalence.

---

## 12.7 Machine-Learning and Deep-Learning Extensions

### 12.7.1 Is machine learning required?

Machine learning and deep learning are not prerequisites for the core harmonization methodology.

The main scientific tasks can be performed using:

- Product-specific ingestion.
- Quality-control rules.
- Geospatial calculations.
- Statistical matching.
- Many-to-many candidate association.
- Published observation operators.
- Common-grid aggregation.
- Statistical evaluation.

These techniques provide a transparent foundation that can be tested before introducing more complex models.

The existing framework should first establish reliable observation records, matching results, independent reference data, and uncertainty information.

### 12.7.2 Why consider machine learning in the future?

Machine learning could be useful when the project has sufficient labelled observations and a clearly defined task.

Potential applications include:

1. Candidate-association ranking.
2. Classification of difficult thermal anomalies.
3. Identification of unusual or poor-quality observations.
4. FRP residual modelling.
5. Fire-event association.
6. Analysis of complex multisensor imagery.

Each application requires a different dataset and evaluation method.

A machine-learning model should not be introduced merely because it is technologically advanced.

### 12.7.3 Potential ML/DL applications

#### A. Candidate-association ranking

A future model could rank candidate MODIS–VIIRS relationships using features such as:

- Centroid distance.
- Footprint IoU.
- Smaller-footprint overlap.
- Temporal difference.
- Pixel area.
- Viewing geometry.
- Available QA information.
- Day/night condition.

Possible approaches:

- Logistic regression.
- Random Forest.
- Gradient-boosted decision trees.

The output could be a calibrated ranking or probability of a reference-supported association, provided the model is trained and validated against appropriate independent labels.

It must not automatically be interpreted as the probability that two observations represent the same physical fire.

#### B. Difficult-case classification

ML may help investigate complex conditions, such as:

- Possible false thermal anomalies.
- Difficult background conditions.
- Ambiguous quality states.
- Selected cloud-related or atmospheric classification problems.

This requires trustworthy labels and clearly defined class categories.

#### C. FRP residual modelling

A model could be investigated to characterize residual differences between sensor measurements after applying a physically motivated baseline method.

Potential input features include:

- Sensor and platform.
- Pixel area.
- Viewing geometry.
- Day/night classification.
- Source QA information.
- Acquisition-time difference.
- Operator-derived FRP.

However, the model should complement rather than replace the physical observation-operator framework.

It should be evaluated to determine whether it adds information beyond the existing analytical method.

#### D. Deep-learning-based spatial analysis

Deep learning could be considered when the project begins to process large image datasets rather than only tabular detection records.

Possible applications include:

- Image-based fire-region identification.
- High-resolution fire-perimeter extraction.
- Optical and thermal image feature analysis.
- Multisensor image representation.
- Temporal analysis of repeated satellite imagery.

Convolutional neural networks or other suitable architectures may be considered depending on the task and available reference labels.

### 12.7.4 ML/DL requirements

Before implementing ML or DL, the project should establish the following:

**A. Suitable training data**

The model requires enough representative examples of the target task.

**B. Independent reference labels**

Training labels should not simply be generated from the same satellite product that the model is supposed to evaluate.

For example, using VIIRS detections as unquestioned ground truth for training a model to decide whether MODIS and VIIRS detections are correct would create a circular evaluation problem.

**C. Geographic and temporal diversity**

Training data should cover different regions, fire types, seasons, and observation conditions.

**D. Independent testing**

The final evaluation should hold out suitable regions, acquisition periods, fires, or granules.

**E. Explainability**

Users should be able to understand which features or evidence contributed to a model result.

**F. Uncertainty estimation**

A model should communicate uncertainty, particularly for conditions outside its training distribution.

Recent wildfire ML/DL reviews identify geographic bias, incomplete labels, heterogeneous evaluation procedures, and limited reproducibility as important challenges [6][7].

### 12.7.5 Model-selection strategy

A suitable progression is:

| Model family | Possible application | Reason for consideration |
| --- | --- | --- |
| Logistic regression | Candidate ranking | Simple and interpretable baseline. |
| Random Forest | Candidate classification | Handles nonlinear relationships and mixed features. |
| Gradient boosting | Candidate ranking or residual analysis | Can model complex tabular relationships. |
| CNN | Image-based analysis | Learns spatial image features. |
| Siamese network | Similarity between image or observation patches | Learns representations from paired examples. |
| Graph-based models | Relationship analysis | Uses the many-to-many candidate graph. |

The project should first compare simpler models against rule-based methods.

A more complex model should only be retained if it provides a measurable improvement on independent evaluation data.

### 12.7.6 Avoiding common machine-learning mistakes

Several risks must be avoided.

**1. Data leakage**

Observations from the same fire, granule, or acquisition period may appear in both training and testing data.

This can produce unrealistically high evaluation scores.

**2. Geographic bias**

A model trained in one region may not generalize to another region with different fire characteristics.

**3. Class imbalance**

Valid fire observations and difficult false-alarm cases may not be equally represented.

**4. Circular validation**

Using the output of MODIS or VIIRS as unquestioned ground truth for evaluating the same product can bias the result.

**5. Overfitting**

A model may perform well on the training dataset but fail on new observations.

**6. Lack of interpretability**

A complex model may produce a prediction without providing enough evidence to explain why.

**7. Uncertainty underestimation**

A model may give high-confidence predictions even when the input conditions are very different from those seen during training.

### 12.7.7 Recommended ML/DL development sequence

```
        RELIABLE OBSERVATION DATA
                    |
                    v
          INDEPENDENT REFERENCE
                LABELS
                    |
                    v
          RULE-BASED BASELINE
                    |
                    v
            SIMPLE ML MODEL
                    |
                    v
          INDEPENDENT EVALUATION
                    |
                    v
         GENERALIZATION ANALYSIS
                    |
                    v
        UNCERTAINTY AND EXPLAINABILITY
                    |
                    v
           OPTIONAL DEEP LEARNING
```

The deep-learning stage should only be pursued if the task genuinely benefits from complex spatial or temporal representations and sufficient data are available.

---

## 12.8 Implementation Risks and Mitigation

The project contains scientific, technical, and operational risks.

The following table identifies major risks and recommended mitigation measures.

| Risk | Potential impact | Mitigation |
| --- | --- | --- |
| Incomplete satellite files | Inaccurate or incomplete analyses | File manifests and ingestion validation |
| Incorrect product decoding | Incorrect observation records | Product-specific decoder tests |
| Missing footprint geometry | Weaker spatial comparison | Explicit geometry-quality status |
| Wrong QA interpretation | Invalid observations included | Product-documentation-based rules |
| Incomplete coverage information | Incorrect opportunity states | Full granule and coverage analysis |
| Incorrect FRP operator configuration | Misleading derived measurements | Reproduce published methods and validate applicability |
| Overly restrictive thresholds | Valid candidate relationships missed | Sensitivity analysis |
| Overly permissive thresholds | False candidate relationships increase | Independent matching validation |
| Regional overfitting | Poor performance outside pilot area | Multi-region evaluation |
| Insufficient reference data | Weak accuracy claims | Explicitly report unverifiable cases |
| Excessive ML complexity | Reduced transparency and development time | Keep physical baseline methods |
| Large data volumes | Slow processing | Spatial indexing, pagination, and optimized storage |
| Missing credentials or external service failure | Interrupted live ingestion | Offline fixtures and controlled optional integrations |
| Loss of raw data | Reduced reproducibility | Immutable storage and checksums |

Risk management should be integrated into the software and experiment design rather than treated as a separate reporting exercise.

---

## 12.9 Future Development Roadmap

The future development strategy should prioritize scientific improvements and build additional functionality in stages.

### Phase 1 — Strengthen the existing foundation

Main objectives:

- Complete and validate MODIS and VIIRS ingestion adapters.
- Improve raw-data preservation.
- Stabilize the common observation schema.
- Add product-aware QC.
- Verify the baseline matching engine.
- Improve automated tests.

Expected outcome: Reliable, traceable satellite observations.

### Phase 2 — Improve spatial and temporal matching

Main objectives:

- Retrieve actual pixel footprint geometries.
- Implement polygon intersection.
- Calculate IoU and smaller-footprint overlap.
- Improve many-to-many association reporting.
- Evaluate matching performance using independent reference cases.

Expected outcome: More defensible cross-sensor candidate relationships.

### Phase 3 — Improve observation and measurement analysis

Main objectives:

- Develop product-level observation opportunity.
- Integrate the published FRP observation operators.
- Compare original and operator-processed FRP.
- Evaluate common-grid analysis.
- Expand sensitivity and ablation experiments.

Expected outcome: Better-supported sensor comparison and activity analysis.

### Phase 4 — Expand geographical applicability

Main objectives:

- Introduce additional study regions.
- Include contrasting fire environments.
- Examine regional threshold sensitivity.
- Conduct geographic holdout experiments.
- Improve independent validation coverage.

Expected outcome: Stronger evidence of generalization.

### Phase 5 — Integrate Sentinel datasets

Main objectives:

- Add Sentinel-3 SLSTR FRP ingestion.
- Evaluate cross-sensor comparison with MODIS and VIIRS.
- Add Sentinel-2 MSI supporting imagery.
- Investigate high-resolution fire-perimeter and burned-area context.
- Develop multi-sensor validation experiments.

Expected outcome: A broader satellite observation framework.

### Phase 6 — Explore ML/DL

Main objectives:

- Build a reliable labelled reference dataset.
- Establish rule-based and statistical baselines.
- Explore candidate ranking and other clearly defined ML tasks.
- Assess geographic transferability.
- Evaluate explainability and uncertainty.
- Introduce deep learning only where justified.

Expected outcome: Evidence-based intelligent extensions without sacrificing scientific transparency.

### Phase 7 — Operational and collaborative improvements

Potential extensions:

- Additional data providers.
- Automated processing workflows.
- Larger-scale storage.
- Multi-user access.
- Saved research analyses.
- Additional export and reporting capabilities.
- Optional near-real-time monitoring.

These features should be considered after the scientific foundation is stable.

---

## 12.10 Prioritization of Future Work

Not every future feature has equal scientific importance.

The following ranking prioritizes improvements by their contribution to the reliability of the core harmonization research.

| Priority | Future task | Scientific importance |
| --- | --- | --- |
| 1 | Full product-level ingestion and QC | Essential data foundation |
| 2 | Reliable pixel-footprint construction | Essential for advanced matching |
| 3 | Observation-opportunity module | Essential for interpreting missing detections |
| 4 | Matching validation with independent evidence | Essential for evaluating associations |
| 5 | Validated FRP observation-operator implementation | Essential for measurement comparison |
| 6 | Common-grid and regional sensitivity experiments | Important for broader activity analysis |
| 7 | Sentinel-3 SLSTR integration | Important thermal-sensor extension |
| 8 | Sentinel-2 MSI integration | Useful supporting spatial information |
| 9 | Multi-region validation | Important for generalization claims |
| 10 | ML/DL experiments | Optional advanced research extension |

This ranking reflects the scientific dependencies of the framework.

For example, machine-learning models should not be prioritized ahead of independent reference data and validated observation records.

---

## 12.11 Expected Long-Term Research Contribution

With the proposed extensions, the project could develop beyond a MODIS–VIIRS comparison application into a broader multi-sensor active-fire analysis framework.

Potential long-term contributions include:

1. A source-preserving observation model for different thermal satellite products.
2. A more detailed representation of spatial relationships between satellite fire footprints.
3. Explicit many-to-many observation associations.
4. Sensor-aware FRP comparison.
5. Observation-opportunity-aware analysis.
6. Multi-resolution and regional fire-activity summaries.
7. Integration of complementary thermal and optical satellite sources.
8. Reproducible and explainable scientific workflows.

These should be described as long-term objectives until they have been implemented and experimentally validated.

The strongest contribution will not necessarily be the number of integrated satellites or the complexity of the algorithms. It will be the quality of the evidence supporting the comparison.

---

## 12.12 Final Limitations and Future Work Summary

The proposed framework has a strong opportunity for further development, but its scientific claims must remain proportional to the available evidence.

The major current challenges are:

- Different sensor footprints and acquisition times.
- Incomplete observation-opportunity information.
- Limitations in source quality and geolocation.
- Ambiguous cross-sensor relationships.
- Product-specific FRP observation behaviour.
- Limited availability of independent reference observations.
- Geographic and temporal variability.
- Uncertainty in transferring methods across additional sensors.

The most useful future extensions are:

| Area | Future direction |
| --- | --- |
| Data | Better product coverage, metadata, and ingestion. |
| Algorithms | Improved footprint matching and event inference. |
| Science | Better uncertainty and independent validation. |
| Geography | Multi-region and cross-ecosystem evaluation. |
| Satellite integration | Sentinel-3 thermal and Sentinel-2 optical support. |
| Intelligence | Carefully validated ML/DL extensions. |

**The central future-work principle is to expand only when the additional data or technology contributes meaningful, testable scientific information.**

The framework should first establish a reliable MODIS–VIIRS comparison, then extend its capabilities to additional satellites and intelligent analysis methods.

# 13. References and Appendices

## 13.1 Introduction

This chapter serves as the reference library and supporting-material section for the entire project.

The preceding chapters explain the scientific problem, data sources, system architecture, methodology, experimental design, results, limitations, and implementation. This chapter provides the supporting information required to understand, verify, reproduce, and extend that work.

It contains:

1. Annotated research-paper references.
2. Official NASA and satellite documentation.
3. Dataset and product specifications.
4. Reviews of relevant GitHub repositories.
5. Google Earth Engine (GEE) scripts and workflows.
6. Experimental tables and templates.
7. Glossary and acronyms.
8. Additional technical and scientific material.

### 13.1.1 How to use this chapter

Different readers can use this chapter for different purposes.

| Reader | Recommended material |
| --- | --- |
| Researcher | Research papers, NASA documentation, and dataset specifications. |
| Developer | GitHub repository reviews, GEE scripts, and API/data dictionaries. |
| Scientific evaluator | Experimental templates, validation references, and uncertainty definitions. |
| New team member | Glossary, acronyms, architecture references, and reading order. |
| Future contributor | Reproducibility templates, software references, and source-data instructions. |

### 13.1.2 Reference-management principles

Every external resource should be recorded with enough information to identify and retrieve it.

For research papers, preserve:

- Paper title.
- Authors.
- Publication year.
- Journal or conference.
- DOI.
- Main research question.
- Important methodology.
- Relevance to our project.
- Limitations.
- Whether the full paper was reviewed.

For satellite products, preserve:

- Product identifier.
- Platform.
- Instrument.
- Collection.
- Product level.
- Spatial resolution.
- Temporal characteristics.
- Source documentation.
- Retrieval date.

For software repositories, preserve:

- Repository name.
- Owner.
- URL.
- Main purpose.
- Programming language.
- Important techniques.
- Licence.
- Review date.
- Relevance to our implementation.
- Limitations and reuse considerations.

A GitHub README is useful for understanding a project's design, but it is not equivalent to independent scientific validation.

---

## 13.2 Research Papers

The following papers form the recommended scientific reading library.

They are organized according to their relevance to active-fire detection, sensor comparison, FRP, validation, and future research.

### 13.2.1 MODIS active-fire algorithm

**Paper R1 — The Collection 6 MODIS Active Fire Detection Algorithm and Fire Products**

- Authors: Louis Giglio, Wilfrid Schroeder, Christopher O. Justice.
- Year: 2016.
- Journal: Remote Sensing of Environment, Volume 178, Pages 31–41.
- DOI: [https://doi.org/10.1016/j.rse.2016.02.054](https://doi.org/10.1016/j.rse.2016.02.054)

**Main contribution**

This paper describes the MODIS Collection 6 active-fire detection algorithm and its associated products.

It is important for understanding:

- Contextual active-fire detection.
- Fire-mask classifications.
- Fire-pixel confidence.
- Detection and commission errors.
- MODIS fire-product characteristics.

**Relevance to our project**

This paper provides the scientific foundation for interpreting MOD14 and MYD14 observations.

It should be used when documenting the origin and interpretation of MODIS active-fire classifications.

**Priority:** Essential.

### 13.2.2 VIIRS 375 m active-fire algorithm

**Paper R2 — The New VIIRS 375 m Active Fire Detection Data Product: Algorithm Description and Initial Assessment**

- Authors: Wilfrid Schroeder, Patricia Oliva, Louis Giglio, Ivan A. Csiszar.
- Year: 2014.
- Journal: Remote Sensing of Environment, Volume 143, Pages 85–96.
- DOI: [https://doi.org/10.1016/j.rse.2013.12.008](https://doi.org/10.1016/j.rse.2013.12.008)

**Main contribution**

The paper describes the VIIRS 375 m active-fire detection algorithm and its initial evaluation.

It discusses the use of VIIRS I-band measurements for active-fire detection and demonstrates the potential of finer spatial sampling for identifying relatively small fires and mapping fire patterns.

**Relevance to our project**

This paper is fundamental for understanding why the VIIRS 375 m product cannot be treated as a direct equivalent of MODIS's approximately 1 km active-fire product.

It should be used when explaining:

- Product differences.
- Detection behaviour.
- Spatial resolution.
- Confidence.
- Fire-pixel characteristics.

**Priority:** Essential.

### 13.2.3 MODIS–VIIRS FRP comparison

**Paper R3 — Comparison of Fire Radiative Power Estimates From VIIRS and MODIS Observations**

- Authors: Fengxiang Li, Xiaoyang Zhang, Souleymane Kondragunta, Ivan Csiszar.
- Year: 2018.
- Journal: Journal of Geophysical Research: Atmospheres, Volume 123, Pages 4545–4563.
- DOI: [https://doi.org/10.1029/2017JD027823](https://doi.org/10.1029/2017JD027823)

**Main contribution**

This study investigates differences between MODIS and VIIRS FRP observations at different geographical scales.

It examines the influence of:

- Satellite viewing zenith angle.
- Fire-cluster characteristics.
- Seasonal conditions.
- Regional and continental aggregation.
- Differences between the two instruments.

**Relevance to our project**

This is one of the most directly relevant papers for our FRP comparison methodology.

It supports the need to examine viewing geometry and aggregation scale rather than assume a universal conversion between sensor measurements.

**Priority:** Essential.

### 13.2.4 Agricultural-fire comparison

**Paper R4 — Intercomparison of MODIS AQUA and VIIRS I-Band Fires and Emissions in an Agricultural Landscape: Implications for Air Pollution Research**

- Authors: Krishna Vadrevu and Kristofer Lasko.
- Year: 2018.
- Journal: Remote Sensing, Volume 10, Issue 7, Article 978.
- DOI: [https://doi.org/10.3390/rs10070978](https://doi.org/10.3390/rs10070978)

**Main contribution**

The research compares MODIS Aqua and VIIRS 375 m fire products in an agricultural landscape, focusing on fire detection and emissions-related implications.

**Relevance to our project**

The study is particularly useful for evaluating cross-sensor differences in agricultural burning environments.

It can inform our study-area selection and the interpretation of small, scattered fire detections.

**Priority:** High.

### 13.2.5 MODIS and VIIRS validation

**Paper R5 — Validation of Active Fire Detection From Moderate-Resolution Satellite Sensors: The MODIS Example in Northern Eurasia**

- Authors: Ivan A. Csiszar, Jeffrey T. Morisette, Louis Giglio.
- Year: 2006.
- Journal: IEEE Transactions on Geoscience and Remote Sensing, Volume 44, Issue 7, Pages 1757–1764.
- DOI: [https://doi.org/10.1109/TGRS.2006.875941](https://doi.org/10.1109/TGRS.2006.875941)

**Main contribution**

The paper discusses validation of binary active-fire detection products using higher-resolution ASTER observations.

It emphasizes that evaluating a satellite fire product requires considering the spatial distribution of flaming within the larger satellite pixel.

**Relevance to our project**

This paper is important for understanding why a single satellite pixel may contain several different fire patterns.

It also supports the need for pixel-level reference information rather than treating the centre coordinate of a satellite observation as complete evidence of fire location.

**Priority:** Essential for validation design.

### 13.2.6 Active-fire validation using ASTER and ETM+

**Paper R6 — Validation of GOES and MODIS Active Fire Detection Products Using ASTER and ETM+ Data**

- Authors: Wilfrid Schroeder, Elaine Prins, Louis Giglio, Ivan Csiszar, Christopher Schmidt, Jeffrey Morisette, Douglas Morton.
- Year: 2008.
- Journal: Remote Sensing of Environment, Volume 112, Issue 5, Pages 2711–2726.
- DOI: [https://doi.org/10.1016/j.rse.2008.01.005](https://doi.org/10.1016/j.rse.2008.01.005)

**Main contribution**

This paper examines sources of omission and commission errors in active-fire products using higher-resolution ASTER and ETM+ information.

**Relevance to our project**

It provides an important reference for constructing independent validation samples and evaluating detection limitations.

**Priority:** High.

### 13.2.7 Regional wildfire evaluation

**Paper R7 — Assessing the Performance of MODIS and VIIRS Active Fire Products in the Monitoring of Wildfires: A Case Study in Turkey**

- Author: Kadir Alperen Coskuner.
- Year: 2022.
- Journal: iForest, Volume 15, Pages 85–94.
- DOI: [https://doi.org/10.3832/ifor3754-015](https://doi.org/10.3832/ifor3754-015)

**Main contribution**

This study compares MODIS MCD14ML and VIIRS S-NPP VNP14IMG against a ground-based fire database across several land-cover types.

It provides a regional perspective on the performance and limitations of active-fire detection products.

**Relevance to our project**

It is useful for designing multi-region experiments and for understanding how detection performance can vary across land-cover types.

**Priority:** High.

### 13.2.8 FRP and biomass combustion

**Paper R8 — Retrieval of Biomass Combustion Rates and Totals From Fire Radiative Power Observations: FRP Derivation and Calibration Relationships Between Biomass Consumption and Fire Radiative Energy Release**

- Authors: Martin J. Wooster, Gareth Roberts, Gareth L. W. Perry, Yoram J. Kaufman.
- Year: 2005.
- Journal: Journal of Geophysical Research: Atmospheres, Volume 110, D24311.
- DOI: [https://doi.org/10.1029/2005JD006318](https://doi.org/10.1029/2005JD006318)

**Main contribution**

The paper discusses how FRP and Fire Radiative Energy can be related to biomass combustion rates and totals using appropriate calibration relationships.

**Relevance to our project**

This paper is important for understanding the potential future use of harmonized fire measurements in biomass-burning research.

However, the relationship between FRP, FRE, and biomass consumption requires additional assumptions and temporal information.

It should be treated as a future extension rather than an automatic output of the initial harmonization framework.

**Priority:** High for future research.

### 13.2.9 FRP and smoke emissions

**Paper R9 — A Method to Derive Smoke Emission Rates From MODIS Fire Radiative Energy Measurements**

- Authors: Charles Ichoku and Yoram J. Kaufman.
- Year: 2005.
- Journal: IEEE Transactions on Geoscience and Remote Sensing, Volume 43, Issue 11, Pages 2636–2649.
- DOI: [https://doi.org/10.1109/TGRS.2005.857328](https://doi.org/10.1109/TGRS.2005.857328)

**Main contribution**

The study investigates relationships between MODIS fire-radiative-energy-related measurements and smoke aerosol emission rates.

**Relevance to our project**

It provides background for possible future applications involving fire emissions and atmospheric impacts.

It should not be used to claim that the current application directly estimates smoke emissions.

**Priority:** Supporting/future research.

### 13.2.10 FRP observation operators

**Paper R10 — Observation Operator and Detection Limits for MODIS and VIIRS Fire Radiative Power Products**

- Authors: Mikhail Sofiev and Rostislav Kouznetsov.
- Year: 2026.
- Journal: Geoscientific Model Development, Volume 19, Pages 10123–10142.
- Published: 26 October 2026.
- DOI: [https://doi.org/10.5194/gmd-19-10123-2026](https://doi.org/10.5194/gmd-19-10123-2026)

**Main contribution**

The paper develops sensor-specific FRP detection-limit relationships and observation operators for:

- Individual satellite pixels.
- Gridded FRP fields.

It considers pixel size, detection sensitivity, day/night conditions, cloud-related missing observations, and grid-level observation characteristics.

It also demonstrates a symmetric approach to comparing MODIS and VIIRS measurements through the two sensor-specific observation operators.

**Relevance to our project**

This is a central methodological reference for the proposed FRP comparison component.

The accompanying implementation should be investigated before developing a separate approximation of the published method.

**Priority:** Essential.

---

## 13.3 Recommended Research-Paper Reading Order

The papers should be read in the following order.

| Reading order | Paper | What to understand |
| --- | --- | --- |
| 1 | Giglio et al. (2016) | MODIS active-fire algorithm. |
| 2 | Schroeder et al. (2014) | VIIRS 375 m detection algorithm. |
| 3 | Csiszar et al. (2006) | Independent validation principles. |
| 4 | Schroeder et al. (2008) | Omission and commission errors. |
| 5 | Li et al. (2018) | MODIS–VIIRS FRP comparison. |
| 6 | Vadrevu and Lasko (2018) | Agricultural-fire comparison. |
| 7 | Coskuner (2022) | Regional wildfire-product evaluation. |
| 8 | Sofiev and Kouznetsov (2026) | FRP observation operators. |
| 9 | Wooster et al. (2005) | FRP, FRE, and biomass combustion. |
| 10 | Ichoku and Kaufman (2005) | Fire energy and smoke emissions. |

### 13.3.1 Research-paper analysis template

Use this template for every paper added to the literature review.

| Field | Notes |
| --- | --- |
| Paper ID |  |
| Full title |  |
| Authors |  |
| Year |  |
| Journal/conference |  |
| DOI |  |
| Research objective |  |
| Research problem |  |
| Sensors/products used |  |
| Study area |  |
| Data period |  |
| Methodology |  |
| Important equations |  |
| Main findings |  |
| Limitations |  |
| Relevance to our project |  |
| Possible implementation implications |  |
| Follow-up questions |  |

A paper should not be described as fully reviewed until its methodology and relevant results have actually been examined.

---

## 13.4 Official NASA and Satellite Documentation

Official documentation should be treated as the primary reference for product structure, collection versions, data access, quality fields, and instrument specifications.

### 13.4.1 MODIS documentation

| Document | Purpose | Link |
| --- | --- | --- |
| MODIS Collection 6 and 6.1 Active Fire Product User's Guide | Product structure, fire masks, confidence, QA, and FRP. | [NASA User Guide](https://www.earthdata.nasa.gov/s3fs-public/2023-09/MODIS_C6_C6.1_Fire_User_Guide_1.0.pdf) |
| MODIS Fire Algorithm Publications | Scientific background on active-fire algorithms. | [MODIS Fire Publications](https://modis-fire.umd.edu/publications.html) |
| MODIS Product User Guides | Official active-fire and burned-area product documentation. | [MODIS Guides](https://www.modis-fire.umd.edu/guides.html) |
| MODIS Instrument Specifications | Orbit, bands, swath, and spatial resolution. | [NASA MODIS Specifications](https://modis.gsfc.nasa.gov/about/specifications.php) |
| MODIS Level-2 Data Access | Archive discovery and product access. | [NASA LAADS DAAC](https://ladsweb.modaps.eosdis.nasa.gov/) |

### 13.4.2 VIIRS documentation

| Document | Purpose | Link |
| --- | --- | --- |
| VIIRS Collection 2 375 m Active Fire Product User's Guide | Product-specific information for VNP14IMG, VJ114IMG, and VJ214IMG. | [NASA User Guide v1.2](https://www.earthdata.nasa.gov/s3fs-public/2025-06/VIIRS_C2_AF-375m_User_Guide_1.2.pdf) |
| VIIRS Product Documentation | Active-fire product details and technical documentation. | [VIIRS Land Product Information](https://viirsland.gsfc.nasa.gov/) |
| VIIRS Instrument Information | Instrument bands and spatial sampling. | [NOAA STAR VIIRS](https://star.nesdis.noaa.gov/jpss/VIIRS.php) |
| JPSS Satellite Information | NOAA polar-orbiting satellite mission information. | [NOAA JPSS](https://www.nesdis.noaa.gov/our-satellites/currently-flying/joint-polar-satellite-system) |
| LAADS Archive | Product-level data and granule access. | [LAADS Web](https://ladsweb.modaps.eosdis.nasa.gov/) |
| LP DAAC | Land-product archive and documentation. | [NASA LP DAAC](https://lpdaac.usgs.gov/) |

### 13.4.3 NASA FIRMS documentation

| Resource | Purpose | Link |
| --- | --- | --- |
| NASA FIRMS | Active-fire data access and mapping. | [FIRMS](https://firms.modaps.eosdis.nasa.gov/) |
| FIRMS Active-Fire Downloads | Download archive and near-real-time data. | [Data Downloads](https://firms.modaps.eosdis.nasa.gov/download/) |
| FIRMS API | Programmatic data access. | [FIRMS API](https://firms.modaps.eosdis.nasa.gov/api/) |
| MAP_KEY Registration | Access identifier for supported FIRMS API services. | [MAP_KEY](https://firms.modaps.eosdis.nasa.gov/api/map_key/) |

### 13.4.4 Earth Engine documentation

| Resource | Purpose | Link |
| --- | --- | --- |
| Earth Engine Data Catalog | Search supported satellite and environmental datasets. | [Data Catalog](https://developers.google.com/earth-engine/datasets/catalog) |
| MODIS Collection 6.1 Fire | Terra daily active-fire grid product. | [MOD14A1.061](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD14A1) |
| MODIS Collection 6.1 Fire | Aqua daily active-fire grid product. | [MYD14A1.061](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MYD14A1) |
| VIIRS Collection 2 Fire | Suomi-NPP daily thermal-anomaly grid product. | [VNP14A1.002](https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP14A1) |
| VIIRS Collection 2 Fire | NOAA-21 daily thermal-anomaly grid product. | [VJ214A1.002](https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VJ214A1) |
| Earth Engine Image Export | Export raster results. | [Image Export Guide](https://developers.google.com/earth-engine/guides/exporting_images) |
| Earth Engine Table Export | Export tabular and vector results. | [Table Export Guide](https://developers.google.com/earth-engine/guides/exporting_tables) |

### 13.4.5 Sentinel documentation

| Resource | Purpose | Link |
| --- | --- | --- |
| Sentinel-2 Mission | Optical instrument and product information. | [ESA Sentinel-2](https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-2) |
| Sentinel-3 Mission | SLSTR and other instrument information. | [ESA Sentinel-3](https://www.esa.int/Applications/Observing_the_Earth/Copernicus/Sentinel-3) |
| Sentinel-2 Earth Engine Collection | Optical imagery for fire-related context. | [Sentinel-2 Earth Engine Catalog](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED) |

---

## 13.5 Dataset and Product Specification Register

This section is particularly important because similar-looking product identifiers can represent different spatial resolutions, product levels, and data structures.

### 13.5.1 MODIS active-fire products

| Product | Platform | Level | Nominal resolution | Description |
| --- | --- | --- | --- | --- |
| MOD14 | Terra | Level 2 | Approximately 1 km | Swath-based active-fire and thermal-anomaly product. |
| MYD14 | Aqua | Level 2 | Approximately 1 km | Swath-based active-fire and thermal-anomaly product. |
| MOD14A1.061 | Terra | Level 3 daily | 1 km | Daily gridded fire-mask composite. |
| MYD14A1.061 | Aqua | Level 3 daily | 1 km | Daily gridded fire-mask composite. |
| MOD14A2.061 | Terra | Level 3, 8-day | 1 km | Eight-day gridded fire-mask composite. |
| MYD14A2.061 | Aqua | Level 3, 8-day | 1 km | Eight-day gridded fire-mask composite. |

**Important distinction:** MOD14 and MOD14A1 are not interchangeable.

MOD14 is a Level-2 swath product. MOD14A1 is a daily Level-3 gridded composite.

The same distinction applies to MYD14 and MYD14A1.

### 13.5.2 VIIRS active-fire products

| Product | Platform | Level | Nominal spatial resolution | Description |
| --- | --- | --- | --- | --- |
| VNP14IMG | Suomi-NPP | Level 2 | 375 m | Swath-based VIIRS I-band active-fire product. |
| VJ114IMG | NOAA-20 | Level 2 | 375 m | Swath-based VIIRS I-band active-fire product. |
| VJ214IMG | NOAA-21 | Level 2 | 375 m | Swath-based VIIRS I-band active-fire product. |
| VNP14A1.002 | Suomi-NPP | Level 3 daily | 1 km grid | Daily product derived from VIIRS 750 m bands. |
| VJ214A1.002 | NOAA-21 | Level 3 daily | 1 km grid | Daily product derived from VIIRS 750 m bands. |

The 375 m Level-2 products are generated separately for each VIIRS platform.

The VIIRS Collection 2 product guide describes the Level-2 swath products as NetCDF4/HDF5 files and identifies the product family as VNP14IMG, VJ114IMG, and VJ214IMG.

### 13.5.3 Google Earth Engine dataset register

The following dataset identifiers were checked against the Earth Engine Data Catalog on 12 November 2026.

| Earth Engine identifier | Platform | Product | Resolution | Important limitation |
| --- | --- | --- | --- | --- |
| `MODIS/061/MOD14A1` | Terra | MOD14A1.061 | 1 km daily | Gridded daily composite. |
| `MODIS/061/MYD14A1` | Aqua | MYD14A1.061 | 1 km daily | Gridded daily composite. |
| `NASA/VIIRS/002/VNP14A1` | Suomi-NPP | VNP14A1.002 | 1 km daily grid | Based on VIIRS 750 m fire product, not 375 m IMG. |
| `NASA/VIIRS/002/VJ214A1` | NOAA-21 | VJ214A1.002 | 1 km daily grid | Based on VIIRS 750 m fire product, not 375 m IMG. |
| `NASA/LANCE/SNPP_VIIRS/C2` | Suomi-NPP | 375 m VIIRS NRT | 375 m | Near-real-time, not considered science quality. |
| `NASA/LANCE/NOAA20_VIIRS/C2` | NOAA-20 | 375 m VIIRS NRT | 375 m | Near-real-time, not considered science quality. |
| `FIRMS` | MODIS-derived | FIRMS NRT | 1 km raster | Rasterized detection locations, not full Level-2 granules. |

The NOAA-21 `VJ214A1.002` collection was added to the Earth Engine Data Catalog in November 2026.

The availability of individual GEE collections changes over time. Always inspect the live catalog before fixing a study period.

The GEE catalogue entry for a daily 1 km product should not be mistaken for access to the original 375 m swath product.

### 13.5.4 Important product fields

The following fields are especially useful when designing the common observation schema.

| Field | Meaning | Important handling rule |
| --- | --- | --- |
| FireMask | Fire classification or mask category. | Interpret according to the specific product guide. |
| FRP | Fire Radiative Power. | Preserve the original value and unit. |
| Confidence | Detection-confidence information. | Preserve the original confidence scheme. |
| QA | Product quality information. | Decode product-specific flags. |
| Brightness Temperature | Thermal brightness measurement. | Do not interpret as physical flame temperature. |
| Latitude/Longitude | Geographical position. | Verify coordinate conventions. |
| Line/Sample | Pixel position in source swath. | Preserve when available. |
| Acquisition Time | Satellite observation time. | Standardize internally to UTC and preserve source information. |
| Pixel Geometry | Ground footprint representation. | Record whether actual boundaries or fallback geometry were used. |

### 13.5.5 Example FireMask classification

The MODIS and related 1 km daily fire-mask products use classes including:

| Class | Meaning |
| --- | --- |
| 0 | Missing or not processed. |
| 1 | Obsolete or unused category in relevant versions. |
| 2 | Not processed for another reason. |
| 3 | Non-fire water pixel. |
| 4 | Cloud. |
| 5 | Non-fire land pixel. |
| 6 | Unknown or unclassified. |
| 7 | Low-confidence fire. |
| 8 | Nominal-confidence fire. |
| 9 | High-confidence fire. |

Always verify the product-specific classification. Do not assume every sensor or product uses an identical mask definition.

### 13.5.6 Product-selection rule

For our core study, use:

- MOD14/MYD14 Level-2 Collection 6.1 where native swath and original geolocation are required.
- VNP14IMG/VJ114IMG/VJ214IMG Level-2 Collection 2 where 375 m VIIRS information is required.
- Daily gridded products in Earth Engine for supporting regional and temporal analyses.
- FIRMS CSV files for rapid inspection and suitable detection-level workflows.

Do not silently replace Level-2 swath records with Level-3 daily composites during pixel-footprint evaluation.

---

## 13.6 GitHub Repository Reviews

This section reviews relevant open-source projects and scientific implementations.

The reviews focus on what each project does, what can be learned from it, and what should not be assumed.

The README and selected project documentation were inspected on 12 November 2026 where retrieval was successful.

### 13.6.1 Repository G1 — FRP_OOp

**Repository:** `fmidev/FRP_OOp`

Link: [https://github.com/fmidev/FRP_OOp](https://github.com/fmidev/FRP_OOp)

**Purpose**

An implementation of observation operators for satellite Fire Radiative Power products.

**Relevant components**

The repository contains:

- Pixel-level observation-operator code.
- Grid-level observation-operator code.
- MODIS and VIIRS processing modules.
- A main driver for running the observation-operator workflow.

**Technology and dependencies**

The README identifies dependencies including:

- SILAM Python 3 toolbox.
- NumPy and supporting scientific libraries.
- Fortran-to-Python interface through f2py3.
- An appropriate Fortran compiler.
- MPI support where configured.

The driver also contains a single-process option when MPI is disabled.

**Relevance to our project**

<badge label="High scientific relevance" color="success" />

This is the most directly relevant scientific implementation because it provides an existing implementation of the FRP observation-operator methodology.

It should be inspected before developing a separate implementation from scratch.

**Lessons for our project**

- Separate pixel-level and grid-level operator calculations.
- Preserve sensor-specific coefficients.
- Treat the operator as a scientific model rather than a simple multiplier.
- Investigate the exact input requirements.
- Reproduce a documented result before integrating it.

**Limitations and integration risks**

- Heavy MODIS processing may require compiled Fortran support.
- The dependency environment is more complex than an ordinary Python package.
- The workflow may need adaptation for our existing FastAPI backend.
- Product compatibility must be verified before use.

**Licence:** GNU General Public License version 3 (GPL-3.0), as present in the repository's LICENSE file.

Study the licence before copying, modifying, or distributing code from this repository.

### 13.6.2 Repository G2 — SILAM Python 3 Toolbox

**Repository:** `fmidev/SILAM_python_3_toolbox`

Link: [https://github.com/fmidev/SILAM_python_3_toolbox](https://github.com/fmidev/SILAM_python_3_toolbox)

**Purpose**

A supporting Python toolbox referenced as a prerequisite by FRP_OOp.

**Relevance to our project**

It is important because the FRP observation-operator implementation depends on this environment.

The FRP_OOp README explicitly identifies it as a prerequisite.

**Review limitation**

The repository README and licence file could not be retrieved successfully during this review. Therefore, no detailed claims are made here about its complete module structure, current maintenance status, or reuse terms.

**Recommendation**

Inspect the repository directly before attempting to install or reuse it.

Check:

- Supported Python versions.
- Required compiled dependencies.
- Installation instructions.
- Licence.
- Compatibility with the current environment.

### 13.6.3 Repository G3 — MODIS-VIIRS-fires

**Repository:** `meredithfranklin/MODIS-VIIRS-fires`

Link: [https://github.com/meredithfranklin/MODIS-VIIRS-fires](https://github.com/meredithfranklin/MODIS-VIIRS-fires)

**Purpose**

A project for processing and clustering MODIS and VIIRS fire detections, including the investigation of persistent combustion sources such as flares and burn pits.

**Technology**

The README describes an R-based workflow using:

- `sf`
- `dbscan`
- `tidyverse`
- `foreach`
- `doParallel`

It uses spatial data processing and HDBSCAN clustering.

**Relevance to our project**

<badge label="Useful for event analysis" color="success" />

This repository is useful for investigating how repeated fire detections can be grouped into persistent spatial sources.

It can inform a future event-inference or persistent-combustion-source module.

**Important distinction**

Its clustering workflow is not the same as footprint-aware pixel-level matching.

Our project should preserve the distinction between:

- Cross-sensor candidate association.
- Repeated observation clustering.
- Physical fire-event inference.

**Reference paper**

Franklin et al. (2025), *Exposures to combustion sources near military operations in Iraq and Afghanistan using satellite observations.*

DOI: [https://doi.org/10.1038/s41370-025-00804-z](https://doi.org/10.1038/s41370-025-00804-z)

**Licence:** MIT, as present in the repository's LICENSE file.

### 13.6.4 Repository G4 — FireFinder

**Repository:** `JaminB/FireFinder`

Link: [https://github.com/JaminB/FireFinder](https://github.com/JaminB/FireFinder)

**Purpose**

A Python utility that reads NASA FIRMS data, filters fire observations using a geographical bounding box, and generates GeoJSON output.

**Main capabilities described in the README**

- Parse FIRMS CSV data.
- Download or process supplied CSV files.
- Filter geographical observations.
- Merge nearby observations using a configurable spatial sensitivity.
- Produce GeoJSON output.

**Relevance to our project**

<badge label="Useful supporting utility" color="success" />

It provides a simple reference for:

- FIRMS CSV ingestion.
- Geographical filtering.
- GeoJSON generation.
- Basic fire-detection grouping.

**Limitations**

The README describes a simple spatial merging approach. It should not be treated as a validated MODIS–VIIRS footprint-matching implementation.

Its distance-based grouping can combine separate observations depending on the selected sensitivity.

**Licence:** No LICENSE file was verified during this review. Do not assume that its code can be copied or redistributed without checking its actual reuse terms.

### 13.6.5 Repository G5 — FireChronicle

**Repository:** `arifinrupom22/FireChronicle`

Link: [https://github.com/arifinrupom22/FireChronicle](https://github.com/arifinrupom22/FireChronicle)

**Purpose**

A client-side application for exploring MODIS and VIIRS FIRMS active-fire data through maps, timelines, comparisons, calendars, and exports.

**Technology**

The README identifies:

- React.
- TypeScript.
- Vite.
- Leaflet.
- Recharts.
- PapaParse.
- Zustand.

**Main features**

- FIRMS CSV ingestion.
- Sensor-aware observation schema.
- Interactive map.
- Daily time-series plots.
- Activity calendar.
- Approximate cross-sensor matching.
- Data-quality reporting.
- CSV and JSON export.

**Relevance to our project**

<badge label="Strong application-design reference" color="success" />

It is especially useful for understanding how to make FIRMS data accessible through a unified user interface.

Its separation of source observations, filters, charts, and export functionality provides useful frontend-design ideas.

**Important limitations**

The project describes itself as a client-only application.

Its matching is based on configurable distance and time thresholds rather than a complete pixel-footprint geometry workflow.

Its synthetic data are explicitly labelled as illustrative and should not be confused with actual satellite observations.

The README also documents that its optional browser-side `VITE_` FIRMS key becomes visible in the built JavaScript. This is an important deployment-security consideration.

**Licence:** MIT, as present in the repository's LICENSE file.

### 13.6.6 Repository G6 — Kiln Watch

**Repository:** `Aalvee-Aarham/kiln-watch`

Link: [https://github.com/Aalvee-Aarham/kiln-watch](https://github.com/Aalvee-Aarham/kiln-watch)

**Purpose**

A burning-activity calendar that harmonizes MODIS and VIIRS information into a longer-term daily activity record.

**Methodology described in its README**

- Identify common observation days and places.
- Estimate sensor-transition correction factors.
- Stratify calibration by region, month, and day/night.
- Normalize activity by cloud-free land area.
- Use bootstrap-derived uncertainty intervals.
- Display historical burning calendars and anomalies.

**Relevance to our project**

<badge label="Strong comparison reference" color="success" />

Kiln Watch provides a useful example of an aggregate statistical harmonization strategy and a user-facing burning-activity calendar.

It is particularly relevant for:

- Long-term fire-activity analysis.
- Sensor-transition diagnostics.
- Coverage-aware calendar design.
- Explaining uncertainty to non-specialists.

**Important distinction**

Its documented approach is primarily based on regional and temporal statistical calibration.

It should not automatically be described as implementing the same per-pixel Level-2 footprint-matching methodology proposed in our project.

The README reports several performance and agreement metrics. These should be described as project-reported results unless independently reproduced using the underlying datasets and validation procedures.

**Licence:** MIT, as present in the repository's LICENSE file.

### 13.6.7 Repository G7 — Pyro-Harmony

**Repository:** `hrishi25-spec/NASA-Space-App-Challenge`

Link: [https://github.com/hrishi25-spec/NASA-Space-App-Challenge](https://github.com/hrishi25-spec/NASA-Space-App-Challenge)

**Purpose**

A fire-intelligence application built around a harmonized burning-activity calendar.

**Methodology and features described in its README and PRD**

- NASA FIRMS archive CSV ingestion.
- Daily sensor-transition correction.
- Day-of-year climatology.
- Percentile-based activity summaries.
- DBSCAN-based hotspot clustering.
- Near-real-time FIRMS ingestion.
- Incident briefing and summary generation.
- Forecasting demonstrations.

**Relevance to our project**

<badge label="Useful comparison and UX reference" color="success" />

It provides useful examples of:

- Daily activity harmonization.
- Historical calendar construction.
- Sensor-transition visualization.
- Fire clustering.
- Operational summaries.
- Processing on relatively modest hardware.

**Important limitations and review observations**

- Its daily statistical rescaling is different from the footprint-aware candidate association and FRP observation-operator methodology proposed in our project.
- Its confidence normalization is a project-specific decision and must not be assumed to establish universal equivalence between MODIS and VIIRS confidence scales.
- Its README and PRD distinguish real FIRMS archive processing from synthetic testing fixtures. Those data categories must remain distinct in any comparison.
- Its forecast features are separate from validating the underlying MODIS–VIIRS harmonization.

No repository licence file was verified during this review. Do not assume that its code can be reused or redistributed without checking the repository's current licence terms.

### 13.6.8 Comparative repository summary

| Repository | Main contribution | Most useful application to our project | Main distinction |
| --- | --- | --- | --- |
| FRP_OOp | Scientific FRP observation operators | FRP measurement methodology | Requires specialized dependencies |
| SILAM toolbox | Supporting scientific environment | FRP_OOp dependency investigation | README and licence not verified |
| MODIS-VIIRS-fires | HDBSCAN clustering | Persistent-source analysis | Not footprint-level matching |
| FireFinder | FIRMS filtering and GeoJSON | Ingestion utility ideas | Simple distance-based grouping |
| FireChronicle | Client-side fire dashboard | Interface and export design | No full scientific backend |
| Kiln Watch | Statistical harmonization and calendar | Regional activity and uncertainty design | Aggregate calibration approach |
| Pyro-Harmony | Daily fire calendar and clustering | User workflows and climatology | Different matching and calibration approach |

### 13.6.9 Lessons from existing repositories

The repository review suggests several useful engineering and research lessons:

1. Separate statistical sensor-transition correction from per-observation matching.
2. Treat HDBSCAN or DBSCAN clustering as a distinct task from cross-sensor candidate association.
3. Keep FRP observation operators separate from simple count rescaling.
4. Clearly distinguish real satellite observations from synthetic fixtures.
5. Make every displayed result traceable to the source dataset.
6. Avoid claiming that a visual grouping represents a confirmed physical fire event.
7. Check code licences before reusing repository implementations.
8. Reproduce published calculations before integrating external scientific code.

---

## 13.7 Google Earth Engine Scripts and Workflows

Google Earth Engine is useful for regional analysis, dataset inspection, time-series generation, and supplementary satellite imagery.

However, the choice of dataset must reflect the research question.

### 13.7.1 Recommended role of GEE

GEE can support:

- Regional fire-activity summaries.
- Daily and monthly activity analysis.
- Common-grid experimentation.
- Optical reference-image investigation.
- Study-area visualization.
- Export of selected raster and vector results.

It should not automatically replace direct retrieval of native Level-2 product files when pixel-level footprints and original swath information are required.

### 13.7.2 Important GEE product distinction

The following distinction must be maintained:

| Dataset | What it provides | Appropriate use |
| --- | --- | --- |
| MOD14A1.061 | MODIS daily 1 km gridded composite | Regional MODIS fire-activity summary |
| MYD14A1.061 | Aqua daily 1 km gridded composite | Regional MODIS fire-activity summary |
| VNP14A1.002 | VIIRS daily 1 km gridded composite from 750 m bands | Regional VIIRS activity summary |
| VJ214A1.002 | NOAA-21 daily 1 km gridded composite from 750 m bands | Regional VIIRS activity summary |
| VNP14IMG | VIIRS native Level-2 375 m swath | Detailed footprint and observation analysis |
| VJ114IMG | NOAA-20 native Level-2 375 m swath | Detailed footprint and observation analysis |
| VJ214IMG | NOAA-21 native Level-2 375 m swath | Detailed footprint and observation analysis |

The GEE 1 km VIIRS composites are not the same product as the 375 m VIIRS Level-2 data.

For the main footprint-aware methodology, the original Level-2 product and its native geolocation information remain necessary.

### 13.7.3 GEE Script 1 — Regional MODIS and VIIRS activity summary

**Purpose**

This script creates a regional summary table using the available daily gridded MODIS and VIIRS active-fire products.

It counts:

- Fire-mask pixels.
- Valid non-fire land pixels.
- Cloud-class pixels.
- Unclassified pixels.
- Not-processed classes.
- Water-class pixels.

The output is designed for preliminary regional comparison and calendar experimentation.

**Important limitation:** These are counts of classified pixels in the selected daily gridded collections. They are not counts of unique physical fires, exact simultaneous fire observations, or native 375 m VIIRS detections.

**Platform:** Google Earth Engine Code Editor, JavaScript.

```
// ============================================================
// GEE SCRIPT 1
// REGIONAL MODIS / VIIRS DAILY FIRE-MASK SUMMARY
// ============================================================

// 1. Import or draw an Area of Interest.
// In the Code Editor, import a geometry and name it "geometry".

var aoi = geometry;

// Dates: end date is exclusive.
var startDate = '2023-01-01';
var endDate   = '2024-01-01';

// 2. Load daily gridded fire products.

var modTerra = ee.ImageCollection('MODIS/061/MOD14A1')
  .filterDate(startDate, endDate)
  .filterBounds(aoi);

var modAqua = ee.ImageCollection('MODIS/061/MYD14A1')
  .filterDate(startDate, endDate)
  .filterBounds(aoi);

var viirsNPP = ee.ImageCollection('NASA/VIIRS/002/VNP14A1')
  .filterDate(startDate, endDate)
  .filterBounds(aoi);

var viirsNOAA21 = ee.ImageCollection('NASA/VIIRS/002/VJ214A1')
  .filterDate(startDate, endDate)
  .filterBounds(aoi);

// 3. Convert FireMask classes into separate binary bands.
//
// Classes used by these daily gridded fire products:
// 3 = water
// 4 = cloud
// 5 = non-fire land
// 6 = unknown / unclassified
// 7-9 = fire classes
//
// These classes must be checked against the relevant
// product documentation before scientific interpretation.

function makeClassBands(image) {

  var fireMask = image.select('FireMask');

  var fire = fireMask.gte(7)
    .and(fireMask.lte(9))
    .rename('fire_pixels');

  var validNonFireLand = fireMask.eq(5)
    .rename('nonfire_land_class');

  var cloud = fireMask.eq(4)
    .rename('cloud_class');

  var unclassified = fireMask.eq(6)
    .rename('unclassified');

  var notProcessed = fireMask.lte(2)
    .rename('not_processed_class');

  var water = fireMask.eq(3)
    .rename('water_class');

  return ee.Image.cat([
    fire,
    validNonFireLand,
    cloud,
    unclassified,
    notProcessed,
    water
  ]).toInt16()
   .copyProperties(image, ['system:time_start']);
}

// 4. Create one summary row for every input image.

function summariseCollection(
  collection,
  sensor,
  platform,
  product
) {

  var imageList = collection.toList(collection.size());

  var features = imageList.map(function(item) {

    var image = ee.Image(item);

    var classBands = makeClassBands(image);

    var counts = classBands.reduceRegion({

      reducer: ee.Reducer.sum(),

      geometry: aoi,

      scale: 1000,

      maxPixels: 1e13,

      tileScale: 4

    });

    return ee.Feature(null, counts)
      .set('sensor', sensor)
      .set('platform', platform)
      .set('product', product)
      .set(
        'date_utc',
        ee.Date(image.get('system:time_start'))
          .format('YYYY-MM-dd')
      )
      .set(
        'time_start',
        image.get('system:time_start')
      );

  });

  return ee.FeatureCollection(features);
}

// 5. Generate sensor/platform-specific summaries.

var terraStats = summariseCollection(
  modTerra,
  'MODIS',
  'Terra',
  'MOD14A1.061'
);

var aquaStats = summariseCollection(
  modAqua,
  'MODIS',
  'Aqua',
  'MYD14A1.061'
);

var nppStats = summariseCollection(
  viirsNPP,
  'VIIRS',
  'Suomi-NPP',
  'VNP14A1.002'
);

var noaa21Stats = summariseCollection(
  viirsNOAA21,
  'VIIRS',
  'NOAA-21',
  'VJ214A1.002'
);

// 6. Combine the summary tables.

var allStats = terraStats
  .merge(aquaStats)
  .merge(nppStats)
  .merge(noaa21Stats);

// 7. Display the study area.

Map.centerObject(aoi, 8);

Map.addLayer(
  aoi,
  {color: 'white'},
  'Study Area',
  false
);

// 8. Display maximum fire-mask occurrence over the
// selected period for each sensor family.

var modisFire = modTerra
  .merge(modAqua)
  .map(function(image) {

    var mask = image.select('FireMask');

    return mask.gte(7)
      .and(mask.lte(9))
      .selfMask();

  })
  .max()
  .clip(aoi);

var viirsFire = viirsNPP
  .merge(viirsNOAA21)
  .map(function(image) {

    var mask = image.select('FireMask');

    return mask.gte(7)
      .and(mask.lte(9))
      .selfMask();

  })
  .max()
  .clip(aoi);

Map.addLayer(
  modisFire,
  {palette: ['orange']},
  'MODIS fire-mask occurrence'
);

Map.addLayer(
  viirsFire,
  {palette: ['red']},
  'VIIRS fire-mask occurrence'
);

// 9. Print the resulting table.

print('MODIS and VIIRS activity summaries', allStats);

// 10. Export the table as CSV.

Export.table.toDrive({

  collection: allStats,

  description: 'MODIS_VIIRS_Daily_FireMask_Summary',

  fileFormat: 'CSV'

});
```

### 13.7.4 Interpretation of Script 1

The output is a per-image, per-platform summary.

For example:

| Date | Platform | Fire pixels | Cloud class | Valid non-fire land |
| --- | --- | --- | --- | --- |
| Example date | Terra | Calculated | Calculated | Calculated |
| Example date | Aqua | Calculated | Calculated | Calculated |
| Example date | Suomi-NPP | Calculated | Calculated | Calculated |
| Example date | NOAA-21 | Calculated | Calculated | Calculated |

Actual values are generated by Earth Engine.

**Important scientific cautions:**

- A fire-mask pixel count is not a unique-fire count.
- Different daily products may have different source-product characteristics.
- A daily composite does not preserve the full set of native swath observations.
- A cloud-class pixel is not equivalent to a complete cloud-free-area estimate.
- The not-processed category must not automatically be interpreted as outside-swath coverage.
- The output does not reconstruct VIIRS 375 m Level-2 footprint geometry.
- The output is a preliminary regional summary, not the final harmonization result.

Use original Level-2 files for the principal footprint-aware matching and FRP observation-operator experiments.

### 13.7.5 GEE Script 2 — Sentinel-2 pre-fire and post-fire context

**Purpose**

This script displays optical imagery around a selected fire period.

It can help investigate:

- Fire-related surface changes.
- Burned-area context.
- Vegetation changes.
- Geographical relationships around selected satellite detections.

It does not provide an independent instantaneous FRP measurement.

**Platform:** Google Earth Engine Code Editor, JavaScript.

```
// ============================================================
// GEE SCRIPT 2
// SENTINEL-2 PRE-FIRE / POST-FIRE CONTEXT
// ============================================================

// Import or draw an Area of Interest.
// Name the imported geometry "geometry".

var aoi = geometry;

// Select windows around a documented fire event.
// Replace these dates with the dates of your study case.

var preStart  = '2024-03-01';
var preEnd    = '2024-03-15';

var postStart = '2024-04-01';
var postEnd   = '2024-04-15';

// 1. Load Sentinel-2 Surface Reflectance Harmonized data.

var sentinel2 = ee.ImageCollection(
  'COPERNICUS/S2_SR_HARMONIZED'
);

// 2. Apply a basic Scene Classification Layer mask.
//
// SCL:
// 3  = cloud shadow
// 8  = medium-probability cloud
// 9  = high-probability cloud
// 10 = cirrus
// 11 = snow / ice
//
// This is a practical starting mask, not a perfect
// cloud or smoke correction.

function maskS2(image) {

  var scl = image.select('SCL');

  var clear = scl.neq(3)
    .and(scl.neq(8))
    .and(scl.neq(9))
    .and(scl.neq(10))
    .and(scl.neq(11));

  return image.updateMask(clear)
    .select(['B12', 'B8', 'B4'])
    .divide(10000)
    .copyProperties(image, ['system:time_start']);

}

// 3. Create pre-fire and post-fire collections.

var preCollection = sentinel2
  .filterBounds(aoi)
  .filterDate(preStart, preEnd)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 40))
  .map(maskS2);

var postCollection = sentinel2
  .filterBounds(aoi)
  .filterDate(postStart, postEnd)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 40))
  .map(maskS2);

// 4. Create median composites.

var preComposite = preCollection
  .median()
  .clip(aoi);

var postComposite = postCollection
  .median()
  .clip(aoi);

// 5. Visualize with SWIR / NIR / Red bands.

var falseColour = {
  bands: ['B12', 'B8', 'B4'],
  min: 0.0,
  max: 0.4
};

Map.centerObject(aoi, 11);

Map.addLayer(
  preComposite,
  falseColour,
  'Pre-fire Sentinel-2'
);

Map.addLayer(
  postComposite,
  falseColour,
  'Post-fire Sentinel-2'
);

// 6. Print the number of available scenes.

print('Pre-fire scene count', preCollection.size());

print('Post-fire scene count', postCollection.size());
```

### 13.7.6 Interpretation of Script 2

The script generates two optical composites for comparison.

The output can support investigation of surface changes around a fire event.

However:

- Optical data may be cloud-obscured.
- The pre-fire and post-fire windows may contain multiple acquisition dates.
- Surface changes may be caused by factors other than fire.
- The imagery does not directly measure instantaneous fire FRP.
- A burned surface is not equivalent to an active-fire detection at the time of the original MODIS or VIIRS acquisition.

Use Sentinel-2 as supporting spatial context and reference evidence for suitable cases, not as a direct thermal FRP replacement.

### 13.7.7 Recommended GEE workflow

| Step | Activity | Output |
| --- | --- | --- |
| 1 | Import study-area geometry | AOI |
| 2 | Select product and date range | Filtered collections |
| 3 | Apply documented mask interpretation | Classified observations |
| 4 | Calculate daily or regional statistics | Summary table |
| 5 | Visualize results | Fire-activity maps |
| 6 | Compare optical context where appropriate | Supporting imagery |
| 7 | Export data | CSV or raster/vector output |
| 8 | Record source and configuration | Reproducibility manifest |

### 13.7.8 GEE export and reproducibility notes

Every GEE export should record:

- Dataset identifier.
- Date range.
- Study-area geometry.
- Processing script version.
- Spatial scale.
- Projection.
- Masking rules.
- Export format.
- Export date.
- Dataset citation.

Earth Engine supports export of tabular and vector results as CSV, GeoJSON, SHP, KML, and other supported formats. Raster exports should preserve their selected projection and scale.

A GEE script should be saved with its associated exported outputs and experiment configuration.

---

## 13.8 Experimental Tables and Templates

The following templates should be maintained as part of the research appendices and project repository.

### 13.8.1 Appendix A — Dataset manifest

| Field | Value |
| --- | --- |
| Dataset ID |  |
| Original filename |  |
| Source provider |  |
| Product ID |  |
| Collection |  |
| Platform |  |
| Product level |  |
| File format |  |
| File size |  |
| SHA-256 |  |
| Acquisition start |  |
| Acquisition end |  |
| Download date |  |
| Study area |  |
| Ingestion status |  |
| Decoder version |  |
| Notes |  |

### 13.8.2 Appendix B — Observation schema dictionary

| Field | Data type | Unit | Nullable | Description |
| --- | --- | --- | --- | --- |
| observation_id | String | — | No | Unique observation identifier. |
| raw_asset_id | String | — | No | Original file reference. |
| sensor | String | — | No | MODIS or VIIRS. |
| platform | String | — | No | Satellite platform. |
| product_id | String | — | No | Original product. |
| collection | String | — | No | Product collection. |
| latitude | Float | Degrees | No | Observation latitude. |
| longitude | Float | Degrees | No | Observation longitude. |
| acquisition_time | Datetime | UTC | No | Observation acquisition timestamp. |
| frp_raw | Float | MW | Yes | Original FRP measurement. |
| confidence_raw | Source-specific | — | Yes | Original confidence representation. |
| source_qa | Source-specific | — | Yes | Original QA fields. |
| footprint_geometry | Polygon | CRS-dependent | Yes | Ground footprint where available. |
| quality_status | String | — | No | Derived processing-quality status. |
| decoder_version | String | — | No | Decoder implementation version. |

The full schema should also document the original source-field names and any transformation rules applied.

### 13.8.3 Appendix C — Matching experiment table

| Experiment ID | Dataset | Spatial method | Spatial parameter | Time parameter | Geometry method | Candidate count | Unmatched count | Reference result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M01 |  | Haversine |  |  | Centre |  |  |  |
| M02 |  | Footprint |  |  |  |  |  |  |