# Procedural Alien Corrosion

I wanted to see what I could do in Houdini with the recursion we were learning in my algorithms class. I figured I'd start with a line, give it a few children and see how far I could push it.

Somewhere along the way I decided I wanted it to look like a parasitic infection. So now it crawls around corners, grows tendrils and develops egg sacs.

[Python source](Houdini/scripts/) · [Playblasts](Houdini/playblasts/) · [Project overview](PAC_Overview.drawio.png) · [Houdini scenes](Houdini/)

![Houdini viewport showing branching tendrils wrapping over an edge with magenta egg sacs growing on the thicker sections](docs/images/egg-sacs.webp)

*Current Houdini prototype. The colors show the branch generations. The magenta eggs are placeholders while I work out where they should grow and how big they should get.*

## Try it in Houdini

I built this in Houdini FX 21.0.512 with Python 3.11. The generator uses Houdini's `hou` module, so it runs inside the scene.

1. Open a `.hip` file in [Houdini](Houdini/). Keep the `scripts` folder beside the scene so the Python SOP can find the generator.
2. Go to `/obj/ALIEN_CORROSION` and select `growth_generator`. Change the seed to get a different growth pattern.
3. Scrub the timeline to watch the branches appear. Try changing the growth delay with the same seed to see what timing alone does to the animation.

If you're here for the code, I'd start with `grow_organism()` in the [Python script](Houdini/scripts/). That's where the recursion happens.

## How I got here

### It started with a pretty sad looking branch

![Early Houdini test with a few white curves and the Python code that advances each point](docs/images/first-branch.webp)

I divided the length of a branch by its number of segments to get a step size. Each step, I added a little randomness to the direction, normalized it and moved forward. I kept the positions in a list so I'd have somewhere to start the children.

Once I had that working, I could pick a point along the branch and run the same function again from there. Then the children could do the same thing.

![An early version of the recursive function alongside its output in Houdini](docs/images/recursion.webp)

If you look at the early code, every child gets `seed + 1`. That explains why so many of those branches look like copies of each other. I ended up giving each child its own seed drawn from the parent's random number generator. I can still get the same organism back by using the same starting seed.

I also gave myself two separate controls. **Persistence** pulls a wandering branch back toward its original direction. **Inheritance** controls how closely a new child follows the direction its parent was heading at the split.

| Coloring each generation | Giving the curves thickness |
| --- | --- |
| ![Branch skeleton colored from the red root to purple tips](docs/images/generations.webp) | ![Swept branches with an uneven, tapered radius](docs/images/thickness.webp) |

### I had to stop passing everything into every function

At one point I had so many arguments going into the recursive call that I kept breaking it every time I changed something. I split the code into three classes.

| Class | What I keep in it |
| --- | --- |
| `GrowthSettings` | The parameters I read from the Houdini node once per cook. |
| `GrowthContext` | The surface, output geometry, attribute handles and branch count shared by the whole organism. |
| `Branch` | One branch's points, direction, radius, seed and timing, plus the methods to generate it and create a child. |

The shared branch count turned out to be pretty important. With five children per branch and five generations after the root, I'd get **3,906 branches** if every attempt succeeded. Depth limits how far down the family tree I go. The branch budget limits how much geometry I actually generate.

### A child could be thicker than its parent

<img src="docs/images/radius-bug.webp" alt="A thick green child starts partway along a much thinner yellow parent" width="480">

I was making each generation thinner and still getting this. The problem was that I'd already tapered the parent. A child starting near the tip could easily be thicker than the part it was growing out of.

I already knew the point where the child started, so I used it to calculate the parent's radius **right there**.

```python
child_radius = self.radius_at(index) * settings.thickness_decay
```

Now a child growing halfway down a thick branch gets a different starting radius than one growing near the tip. I use `curveu` to taper the branch along its length and add some variation to `pscale` to get those swollen sections.

### The sphere worked. Then I tried a box.

The first time I saw it follow a sphere I thought I'd figured out surface growth. On a sharp box the points piled up at the edges. When I got them moving around the corner, the tendrils went straight through it.

| Cutting through the corner | Wrapping onto the next face |
| --- | --- |
| ![Side view with a curved tendril disappearing inside the sharp outline of a box](docs/images/corner.webp) | ![Tendrils extending down the face of a box and continuing across the bottom](docs/images/cube.webp) |

I ended up splitting the job between Python and Houdini. Python grows the curves along a smoother version of the surface. It samples the surface normal every few points and removes the part of the direction pointing into or away from the surface. Sampling every single point was getting expensive.

![The growth proxy feeding the Python generator, alongside a viewport test on a box](docs/images/growth-proxy.webp)

In VEX I use a signed distance field to check how far each point is from the original surface. Its gradient gives me a direction to move the point. I use the tendril's radius to decide how far out its center should sit, so a little of the flesh stays embedded.

Then I put a Mountain SOP on the sphere and broke it again.

| Correcting points individually | After the feedback loop |
| --- | --- |
| ![Red tendrils with sharp kinks where the underlying surface changes direction](docs/images/before.webp) | ![White tendrils with smoother bends across the same rough surface](docs/images/after.webp) |

I got a better result by making smaller corrections over several passes and relaxing the curves between them. That introduced another issue. The parent and child could move apart because they had separate points at the junction. I kept track of which parent point each child came from so I could reconnect them after moving the curves.

### Getting the timing right

I wanted a branch to grow past a junction a little before anything started coming out of it. So I store the time in seconds when growth reaches each point in `growth_time`.

For example, if a branch takes five seconds to grow, it'll reach a point 30% of the way along after 1.5 seconds. With another half second of delay, the child starts growing at two seconds. By then the parent is already 40% of the way along.

That let me generate the whole skeleton first and animate the reveal downstream. I also rounded the growing tips with Sweep. It rounded the other end too, which left little bumps sticking out of the parents. Shrinking the first ring of each branch tucked those back inside.

### The eggs

I started out picking point numbers by hand. That got old pretty fast.

Now I filter out the thinner sections, use Point Cloud Reduce to space out the candidates and sort the remaining points by thickness. I keep the original points so each egg already knows when the tendril reached it.

The surface normal tells the egg which way is out. The direction of the tendril gives it a little lean. Thicker sections get bigger eggs, and each one grows after a short delay.

## Where I'm taking it

I want the swollen parts to look like the skin is stretching thin enough that you can see something glowing underneath. The plan is to model the egg sacs in Maya, replace the temporary geometry and bring the animation into Unreal Engine for materials, lighting and the final presentation.
