# Rider body reference

**Status:** shape reference for the rider's body. It is not a scope decision and not an architecture authority.  
**Date:** 2026-12-24

![Six grey renders of the Generic Cyclist Model, a smooth male body in a riding pose without bike: sprint position in the top row and time trial position in the bottom row, each seen from the front, from the side and from above.](assets/yacs_rider_body_reference.jpg)

The picture is our own grey preview of the original files.

## What it is

The **Generic Cyclist Model**: the mean geometry of 3D scans of 14 male elite cyclists who sat on their own bikes. The riders weigh 63 to 85 kg and are 172 to 192 cm tall. The time trial position comes from all 14 riders, the sprint position from part of them.

## Source

- Dataset: Terra, Brown, Sciacchitano, Huysmans, Vloemans, van der Waals, Burton and Thompson (2024), "Data underlying the publication: A Generic Cyclist Model for aerodynamic investigation", 4TU.ResearchData, <https://doi.org/10.4121/a6bafb56-588e-40cd-a304-4a1cd61a312d>, CC0.
- Paper: Terra, Brown, Vloemans, van der Waals, Sciacchitano, Burton, Thompson and Huysmans (2024), "A Generic Cyclist Model for aerodynamic investigation: Design, geometry & first aerodynamic analysis of a male time-trial and sprint model", Journal of Wind Engineering and Industrial Aerodynamics 252, 105829, <https://doi.org/10.1016/j.jweia.2024.105829>.

The licence does not require a credit. The authors kindly ask to be cited, so cite both when you use the model.

## How to get it

The two STL files (about 80 MB each) are **not in this repository**. Download them from the dataset page and check the hashes:

| File | SHA-256 |
|---|---|
| `GCM_SPRINT.stl` | `e8bd99eb1bb5e868251fb01e54249d64e91779ed4db2feba95b1b78f6be66368` |
| `GCM_TT.stl` | `d02d917b911c268322254d6386eac80e43011b559aa673c7dc655356cd0d0214` |

Units are millimetres, z is up, the rider faces -y.

## How we use it

- The rider's body gets as close to this shape as possible, in the same pose and at the same height.
- The sprint file is for the fit. The time trial file is the independent check.
- Numbers from the paper, table 2:

| Measure | Sprint | Time trial |
|---|---|---|
| Shoulder width | 400 mm | 370 mm |
| Hip width | 335 mm | 335 mm |
| Elbow width | 460 mm | 210 mm |

## What it cannot give

- It is a still scan in thin kit. There is no motion.
- The mean of many riders smooths out the muscle edges.
- Hands and feet come from a template.
- The elbow bone, the kneecap, the tendons and the muscle shapes stay our own work.
- The look (light, colours, kit, face) follows [`RIDER_LOOK_TARGET.md`](RIDER_LOOK_TARGET.md).

## Research behind the motion of the body

"Abstract only" marks a paper that we read only as an abstract.

Muscle shape:

- Calf, inner head, ultrasound during cycling: thickness changes by 1.6 to 2.6 mm over the pedal stroke. Dick and Wakeling 2017, doi 10.1152/japplphysiol.01050.2016.
- Calf, outer head: up to 41 percent thicker in an isometric contraction. Review by Wakeling and others, PubMed Central PMC3130442 (no doi recorded).
- Outer thigh muscle at rest: about 3 percent thinner with the knee bent than straight. Study of 32 footballers, Leeds Beckett repository, eprint 9216 (no doi recorded). Abstract only.
- Elbow flexors get thicker when they contract, mostly with the elbow already bent. Akagi and others 2012, doi 10.1123/jab.28.1.63. Abstract only.

Muscle timing and effort:

- When each thigh muscle switches on and off in the pedal stroke, measured with electrodes inside the muscle. PubMed Central PMC4983295 (no doi recorded).
- Standing uphill against seated: more work of buttock, thigh, arm, belly and back muscles. Duc and others 2008, doi 10.1016/j.jelekin.2006.09.007. Abstract only.
- Harder riding: the elbows bend more and the back goes lower. Holliday and others 2023, doi 10.1080/14763141.2019.1640279. Abstract only.
- On the hoods and in the drops the triceps does most of the measured arm work. Recreational riders, SciTePress 2025, paper 136770 (no doi recorded).

Trunk and shoulder:

- Seated, the pelvis turns about 3 degrees and rolls about 2 degrees towards the leg that pushes. Sauer and others 2007, doi 10.1249/mss.0b013e3181568b66. Abstract only.
- On the bike the lower back is rounded and the chest part of the spine is straighter than in standing. Muyor 2015, doi 10.3233/bmr-140506. Abstract only.
- When a person leans on the arms and pushes away, the shoulder blade turns inward and downward. Lunden and others 2010, doi 10.1016/j.jse.2009.06.003. Abstract only; a wall push-up, not cycling.
- The collar bone and the shoulder blade both turn when the arm rises. Ludewig and others 2009, doi 10.2106/jbjs.g.01483. Abstract only.
- Better riders balance more with a small lean of the body and less with the handlebar. Cain and others 2016, doi 10.1371/journal.pone.0149340. Abstract only.

Build and method:

- Body mass of 76 male professional riders: climbers 63.8 kg, all-rounders 68.8 kg, flat specialists 74.5 kg (means). Sánchez-Muñoz and others 2023, doi 10.1080/17461391.2022.2132879. Abstract only.
- Shapes tied to single joints and to the skin near them look more real than shapes tied to the whole body. Osman and others 2020, arXiv 2008.08535. We take the idea only, no model and no data.

Not found:

- Shoulder blade movement on the hoods of a road bike.
- Biceps thickness by elbow angle, in centimetres.
- Shoulder joint breadth of professional riders.

## Status on 2026-12-24

- The reference is chosen by the owner.
- The fit is **not done**.
- The rider's look is **not accepted**.

Provenance record: [`legal/DEPENDENCY_PROVENANCE.md`](legal/DEPENDENCY_PROVENANCE.md), entry "Generic Cyclist Model body reference".
