# Team plan: from two drafts to one rideable map

**Status:** frozen, approved by the owner on 2026-12-26. Only the owner changes it. Progress is not recorded here.  
**Place in the documentation:** the order of work inside milestone M3 and towards the first ride. [`ROADMAP.md`](ROADMAP.md) stays the authority for milestones and [`PRODUCT_REQUIREMENTS.md`](PRODUCT_REQUIREMENTS.md) for scope.

## Where we start

There is no single finished map. There are two drafts in Unreal 5.9:

- a **look draft** of the start of the route, with asphalt, rock, plants and light;
- a **road draft** of the first 1,200 m, with a new road line from data we may use in the game, still in plain colours and with known faults.

The plan joins them on a short piece first, then repairs the road, then carries the look along it. The rider is built at the same time.

Neither draft has an accepted look. Station numbers below belong to the road draft.

## Step 1: a joined sample of up to 100 m, and the rider in motion

Place: 192–292 m. The fault list of the road draft has no entry between 192 and 262 m and four small edge drops on the right after that, the largest 0.49 m. Here the road passes under its own loop through a stone arch. The arch model was made for the old road line, so the fit is checked first. If the new road does not pass through it, the sample moves to 736–789 m, a stretch of 53 m without an entry in the fault list. Neither the road nor the arch is moved to make them fit.

- Look plan for the sample: asphalt and lines, ground, rock, plants, light. Only assets we already have.
- One draft level with the new road, the terrain and that look, built in one shared Unreal session of at most two hours.
- Rider: finish the kit and the hip, then a quick grey film of riding.
- One independent check of each package.

**Done when** the owner has seen three pictures from the saddle, a before and after pair, a short ride film and the rider film, and has said yes or no to each.

## Step 2: repair the road on 0–1,200 m, and the rider in Unreal

One kind of fault at a time:

1. road too wide at 683–702 m;
2. terrain above the asphalt;
3. asphalt edge above the terrain; a wall is added only where measurements and a photo support a real one, one place at a time;
4. needles and loose chunks in the terrain, and two places where the road height is wrong.

The rider and the bike go into Unreal with the existing motion.

The owner is asked once, with pictures, about the height of the viaduct and about real walls at places that break the edge limit.

**Done when** the faults have been counted again and there are fewer of each kind, and the rider pedals in Unreal.

## Step 3: one map and the first real ride

- The look moves from the sample to the repaired road, 300 m at a time.
- The rider rides the first 1,200 m with speed from power and slope. The code for this needs a separate yes from the owner.
- Speed is measured against the goal of 60 frames per second at 1080p.
- The licences of every texture, model, motion and data source in use are checked before this step.

**Done when** the owner can ride or watch the first 1,200 m from start to end on the new road.

## Step 4: after the owner accepts step 3

The next kilometres of the route, the rider's face and cloth folds, a colour film, sound and later ideas.

## Who does what

| Role | Work |
|---|---|
| Coordinator | Order of work, consent for each Unreal run, reads every picture, questions to the owner |
| Unreal engineer | Road, terrain, Unreal packages and runs |
| Environment artist | Look plan and look changes in the shared session |
| Animator | Rider and bike |
| Tester | One independent check per finished package |
| Licence adviser | Licence list before step 3 |
| Auditor | Map saves and disputed results |
| Record keeper | Project state after each step |

## What the plan does not change

- Limits and checks stay as they are.
- The owner alone accepts a look, buys, deletes, publishes, merges and saves the old map.
- No BTIB or share-alike road data goes into the game.
- The plan gives no dates.
