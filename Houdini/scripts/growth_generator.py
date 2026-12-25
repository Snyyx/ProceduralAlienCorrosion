import hou
import random

# ---------------------------------------
# Settings class
# ---------------------------------------
class GrowthSettings:
    def __init__(self, node):

        # General
        self.seed = node.evalParm("seed")
        self.length = node.evalParm("length")
        self.segments = node.evalParm("segments")

        # Growth
        self.noise = node.evalParm("noise")
        self.persistence = node.evalParm("persistence2")
        self.inheritance = node.evalParm("inheritance")
        self.length_decay = node.evalParm("length_decay")
        self.resolution_decay = node.evalParm("resolution_decay")

        # Branching
        self.branch_probability = node.evalParm("branch_probability")
        self.child_count = node.evalParm("child_count")
        self.depth = node.evalParm("depth")
        self.max_branches = node.evalParm("max_branches")

        # Thickness
        self.base_radius = node.evalParm("base_radius")
        self.thickness_decay = node.evalParm("thickness_decay")
        self.tip_ratio = node.evalParm("tip_ratio")

        # Optimization
        self.sample_interval = node.evalParm("sample_interval")

        # Animation
        self.growth_speed = node.evalParm("growth_speed")
        self.min_growth_delay = node.evalParm("min_growth_delay")
        self.max_growth_delay = node.evalParm("max_growth_delay")
        

# ---------------------------------------
# Growth Context class
# ---------------------------------------
class GrowthContext:
    def __init__(self, node):
        # instance attributes
        self.settings = GrowthSettings(node)
        self.branch_count = 0
        self.surface_geo = node.inputGeometry(0)
        self.geo = node.geometry()
        self.geo.clear()

        # Houdini Attributes
        # ---------------------------------------

        # Radius attribute
        self.radius_attrib = self.geo.addAttrib(
            hou.attribType.Prim,
            "radius",
            0.0
        )

        # Tapering attribute
        self.curveu_attrib = self.geo.addAttrib(
            hou.attribType.Point, # creates the point attribute
            "curveu", # name
            0.0 # default value (Making it a float)
        )

        # Generation attribute
        self.generation_attrib = self.geo.addAttrib(
            hou.attribType.Prim, # creates a primitive attribute
            "generation", # The name of the attribute
            0 # its default value (Also means it's an integer)
        )

        # Growth Time attribute
        self.growth_time_attrib = self.geo.addAttrib(
            hou.attribType.Point, # creates a point attribute
            "growth_time", # The name of the attribute
            0.0 # its default value (Also means it's an float)
        )
        
        # Parent's Point attribute
        self.parent_pt_attrib = self.geo.addAttrib(
            hou.attribType.Point, # creates a point attribute
            "parent_pt", # The name of the attribute
            -1 # its default value (Also means it's an int)
        )

# ---------------------------------------
# Branch class
# ---------------------------------------
class Branch:
    def __init__(self, 
                 context,
                 starting_pos, 
                 direction, 
                 length, 
                 segments, 
                 seed, 
                 generation, 
                 radius,
                 start_time,
                 parent_pt=-1):

        # Branch variables
        self.context = context
        self.starting_pos = starting_pos
        self.direction = direction
        self.length = length
        self.segments = segments
        self.seed = seed
        self.generation = generation
        self.radius = radius
        self.positions = []
        self.point_numbers = []
        self.start_time = start_time
        self.parent_pt = parent_pt

    # Branch methods
    # ---------------------------------------

    # Radius at current position
    def radius_at(self, index):
        attachment = index / self.segments
        tip_radius = self.radius * self.context.settings.tip_ratio

        # Lerp to get radius on a specific point regardless of tapering
        local_radius = (
            self.radius * (1 - attachment) + tip_radius * attachment
        )

        return local_radius

    # Direction at current position
    def direction_at(self, index):
        # Handling last index in the list
        if index == len(self.positions) - 1:
            return (self.positions[index] - self.positions[index - 1]).normalized()
        
        # Direction is the next position - the current one normalized
        return (self.positions[index + 1] - self.positions[index]).normalized()

    # Generate a branch
    def generate(self):
        context = self.context
        settings = context.settings

        # Create the branch geometry
        branch = context.geo.createPolygon()
        branch.setIsClosed(False)
        
        # Setting attribute values
        branch.setAttribValue(context.generation_attrib, self.generation)
        branch.setAttribValue(context.radius_attrib, self.radius)
    
        # Calculate step size and normalize direction
        step_size = self.length / self.segments
        direction = self.direction.normalized()
        initial_direction = hou.Vector3(direction)
    
    
        # Starting position
        current_pos = hou.Vector3(self.starting_pos)
    
        # Initialize random seed
        rng = random.Random(self.seed)
    
        # Loop through each point
        for i in range(self.segments + 1):
    
            # Create a point
            point = context.geo.createPoint()
    
            # Sample the environment periodically
            if i % settings.sample_interval == 0:
    
                # Find closest primitive
                prim, u, v, distance = context.surface_geo.nearestPrim(current_pos)
    
                # Retrieve surface normal
                surface_normal = prim.normal().normalized()
    
                # Closest surface position
                surface_position = prim.positionAtInterior(u, v)
    
                # Update current position
                current_pos = surface_position
    
            # Set point position
            point.setPosition(current_pos)
    
            # Normalized position along the branch
            point.setAttribValue(context.curveu_attrib, i / self.segments)

            # Setting growth time attribute to current point
            point.setAttribValue(context.growth_time_attrib, self.growth_time_at(i))
            
            # Parent attachment
            if i == 0:
                point.setAttribValue(context.parent_pt_attrib, self.parent_pt)
    
            # Connect point to the branch
            branch.addVertex(point)
    
            # Save position for child branches
            self.positions.append(point.position())
            # point number is not a position. it's like point number 1889 on the geo. Retrieves all of them on our attached geo.
            self.point_numbers.append(point.number())
    
            # Stop once we reach the last point
            if i == self.segments:
                break
    
            # Generate random directional variation
            variation = hou.Vector3(
                rng.uniform(-settings.noise, settings.noise),
                rng.uniform(-settings.noise, settings.noise),
                rng.uniform(-settings.noise, settings.noise)
            )
    
            # Update and normalize direction
            direction = (direction + variation).normalized()
    
            # Apply persistence (LERP)
            direction = (
                direction * (1 - settings.persistence)
                + initial_direction * settings.persistence
            ).normalized()
    
            # Project direction onto the surface
            direction_dot_normal = direction.dot(surface_normal)
    
            direction = (direction - direction_dot_normal * surface_normal).normalized()
    
            # Advance to the next position
            current_pos += direction * step_size

    def create_child(self, rng):
        settings = self.context.settings

        # Random index
        index = rng.randint(int(self.segments*0.2), int(self.segments*0.9))
        
        # Inherited thickness
        child_radius = self.radius_at(index) * settings.thickness_decay
        # --------------------------------------------------------------------------------------

        # Direction vectors with randomness
        parent_direction = self.direction_at(index)
        random_direction = hou.Vector3(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)).normalized()

        # Calculate child parameters
        child_pos = self.positions[index]
        # ptnum
        parent_pt = self.point_numbers[index]
        # Lerp random direction, parent direction with t = inferitance
        child_direction = (random_direction * (1-settings.inheritance) + parent_direction * settings.inheritance).normalized()
        child_length = self.length * settings.length_decay
        child_segments = max(1, int(self.segments * settings.resolution_decay))
        child_seed = rng.randint(0,2000000)

        # Separate random generator for animation only
        timing_rng = random.Random(f"timing_{child_seed}")

        # Random delay
        random_delay = timing_rng.uniform(settings.min_growth_delay, settings.max_growth_delay)

        # Moment when a child branch should start growing
        arrival_time = self.growth_time_at(index)
        child_start_time = arrival_time + random_delay


        # Child branch object
        child_branch = Branch(
            self.context,
            child_pos,
            child_direction,
            child_length,
            child_segments,
            child_seed,
            self.generation + 1, # To reach our base case
            child_radius,
            child_start_time,
            parent_pt
        )

        return child_branch

    # Number of seconds to grow
    def duration(self):
        # Time = distance / speed (Physics stuff)
        return self.length / self.context.settings.growth_speed

    # Exact time a specific point starts growing. 
    # Same deal as the rest of the index specific calculations: LERP from start to end using an index
    def growth_time_at(self, index):
        attachment = index / self.segments # Normalize the index
        end_time = self.start_time + self.duration()

        return self.start_time * (1 - attachment) + end_time * attachment
        

    

# Retrieve current node and geometry
node = hou.pwd()

# Initialize growth context
context = GrowthContext(node)

# --------------------------------------------------
# GROW ORGANISM
# --------------------------------------------------

def grow_organism(branch):
    context = branch.context
    settings = context.settings

    # Is the budget reached?
    if context.branch_count >= settings.max_branches:
        return
    
    # Generate the current branch
    branch.generate()
    context.branch_count += 1

    # Base case
    if branch.generation >= settings.depth:
        return

    rng = random.Random(branch.seed)

    for i in range(settings.child_count):
        if rng.random() >= settings.branch_probability:
            continue

        child_branch = branch.create_child(rng)
        grow_organism(child_branch)


# --------------------------------------------------
# GENERATE ORGANISM
# --------------------------------------------------

# Our main branch
root_branch = Branch(
    context,
    hou.Vector3(0, 0, 0),   # Starting position
    hou.Vector3(0, 0, 1),   # Direction
    context.settings.length,# Length
    context.settings.segments,# Segments
    context.settings.seed,  # Seed
    0, # Generation
    context.settings.base_radius, # Radius
    0.0 # Start Time
)

# Generate the whole thing
grow_organism(root_branch)