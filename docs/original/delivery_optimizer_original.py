################################################
#          Optimization Strategies             #
#             for Local Package                # 
#            Delivery Operations               #
################################################
#                                              #
# Professor:                                   #
#   - Dr. Mohammed Khalil                      #
#                                              #
# Authors:                                     #
#   - Name: Amir Al-Rashayda                   #
#     ID: 1222596                              #
#                                              #
#   - Name: Mahmoud Zabade                     #
#     ID: 1222936                              #
#                                              #
# Description: Optimization of package         #
# delivery routes using metaheuristics         #
# (SA & GA) to minimize cost and               #
# handle constraints.                          #
#                                              #
################################################


# Necessary imports
import math
import random
import copy
import time
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import os
import numpy as np # For calculating distance more easily

# --- Configuration Parsing (Use V1.1 Parser from previous step) ---
def parse_config_file(filename="delivery_config.txt"):
    """
    Reads and parses the delivery configuration file to extract problem parameters.
    
    This function reads a configuration file that contains:
    - Grid dimensions (X and Y)
    - Shop location
    - Number of vehicles and their capacities
    - Number of packages and their details (ID, coordinates, weight, priority)
    
    Args:
        filename (str): Path to the configuration file. Defaults to "delivery_config.txt"
        
    Returns:
        dict: A configuration dictionary containing:
            - grid_size_x: Width of the delivery area
            - grid_size_y: Height of the delivery area
            - shop_location: (x,y) coordinates of the shop
            - num_vehicles: Total number of available vehicles
            - vehicle_capacities: List of weight capacities for each vehicle
            - num_packages: Total number of packages to deliver
            - packages: List of package dictionaries with their details
            - packages_dict: Dictionary mapping package IDs to their details
            
    Raises:
        FileNotFoundError: If the configuration file doesn't exist
        ValueError: If there are parsing errors in the configuration
    """
    # Initialize the configuration dictionary with default values
    # This will store all the problem parameters we read from the file
    config = {
        'grid_size_x': None,        # Width of the delivery area
        'grid_size_y': None,        # Height of the delivery area
        'shop_location': (0.0, 0.0), # Default shop location at origin
        'num_vehicles': None,       # Will store total number of vehicles
        'vehicle_capacities': [],    # Will store weight capacity for each vehicle
        'num_packages': None,       # Will store total number of packages
        'packages': []              # Will store details of each package
    }
    
    # These variables help us track how many items we expect to read
    expected_capacities = 0  # How many vehicle capacities we should read
    expected_packages = 0    # How many packages we should read
    reading_state = None    # Tracks which section of the file we're reading

    try:
        # Open and read the configuration file line by line
        with open(filename, 'r') as f:
            # Process each line in the file, keeping track of line numbers
            for line_num, line in enumerate(f, 1):
                # Clean up the line by removing whitespace
                line = line.strip()
                
                # Handle comments and section headers
                if not line or line.startswith('#'):
                    # Check if this line marks the start of a new section
                    if '# Vehicle Capacities' in line:
                        reading_state = 'capacities'  # Next lines will be vehicle capacities
                        continue
                    elif '# Package Details' in line:
                        reading_state = 'packages'    # Next lines will be package details
                        continue
                    else:
                        continue  # Skip other comments and empty lines

                # Process configuration parameters (lines with colons)
                if ':' in line and reading_state is None:
                    # Split the line into key and value
                    key, value = line.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    try:
                        # Store the appropriate value based on the key
                        if key == 'GRID_SIZE_X':
                            config['grid_size_x'] = int(value)  # Convert to integer
                        elif key == 'GRID_SIZE_Y':
                            config['grid_size_y'] = int(value)  # Convert to integer
                        elif key == 'NUM_VEHICLES':
                            config['num_vehicles'] = int(value)  # Convert to integer
                            expected_capacities = config['num_vehicles']  # Set expected count
                        elif key == 'NUM_PACKAGES':
                            config['num_packages'] = int(value)  # Convert to integer
                            expected_packages = config['num_packages']  # Set expected count
                    except ValueError:
                        print(f"W: Invalid numeric value for '{key}' L{line_num}")
                        return None

                # Process vehicle capacity values
                elif reading_state == 'capacities' and config['num_vehicles'] is not None:
                    # Keep reading capacities until we have the expected number
                    if len(config['vehicle_capacities']) < expected_capacities:
                        try:
                            # Convert the line to a float and add to capacities list
                            config['vehicle_capacities'].append(float(line))
                        except ValueError:
                            print(f"W: Invalid capacity value L{line_num}")
                            return None
                    # If we've read all expected capacities, reset the reading state
                    if len(config['vehicle_capacities']) == expected_capacities:
                        reading_state = None

                # Process package details
                elif reading_state == 'packages' and config['num_packages'] is not None:
                    # Keep reading packages until we have the expected number
                    if len(config['packages']) < expected_packages:
                        # Split the line into its components
                        parts = line.split()
                        if len(parts) == 5:  # Each package should have 5 fields
                            try:
                                # Create a package dictionary with all its details
                                pkg = {
                                    "id": int(parts[0]),      # Package ID
                                    "x": float(parts[1]),     # X coordinate
                                    "y": float(parts[2]),     # Y coordinate
                                    "weight": float(parts[3]), # Package weight
                                    "priority": int(parts[4])  # Delivery priority
                                }
                                config['packages'].append(pkg)
                            except ValueError:
                                print(f"W: Invalid package data L{line_num}")
                                return None
                        else:
                            print(f"W: Incorrect fields for package L{line_num}")
                            return None
                    # If we've read all expected packages, reset the reading state
                    if len(config['packages']) == expected_packages:
                        reading_state = None

        # Validate the configuration to ensure all required data is present
        # Check if we have the correct number of vehicle capacities
        if config['num_vehicles'] is not None and len(config['vehicle_capacities']) != config['num_vehicles']:
            print(f"E: Expected {config['num_vehicles']} capacities, found {len(config['vehicle_capacities'])}.")
            return None
            
        # Check if we have the correct number of packages
        if config['num_packages'] is not None and len(config['packages']) != config['num_packages']:
            print(f"E: Expected {config['num_packages']} packages, found {len(config['packages'])}.")
            return None
            
        # Check if all essential configuration items are present
        if not all([
            config['grid_size_x'],
            config['grid_size_y'],
            config['num_vehicles'] is not None,
            config['num_packages'] is not None
        ]):
            print("E: Essential config items missing.")
            return None

        # Create a dictionary for quick package lookup by ID
        # This makes it easier to find package details when we need them
        config['packages_dict'] = {pkg['id']: pkg for pkg in config['packages']}
        
        # Verify that we don't have duplicate package IDs
        if len(config['packages_dict']) != config['num_packages']:
            print("E: Duplicate package IDs found.")
            return None

        return config

    except FileNotFoundError:
        print(f"E: Config file '{filename}' not found.")
        return None
    except Exception as e:
        print(f"E: Unexpected parsing error: {e}")
        return None

# --- Helper Functions ---
def euclidean_distance(p1, p2):
    """
    Calculates the Euclidean distance between two points in 2D space.
    
    This function is used to calculate the distance between:
    - The shop and delivery locations
    - Different delivery locations
    - The last delivery location back to the shop
    
    Args:
        p1 (tuple/list): First point coordinates (x1, y1)
        p2 (tuple/list): Second point coordinates (x2, y2)
        
    Returns:
        float: The straight-line distance between the two points
        
    Example:
        >>> euclidean_distance((0, 0), (3, 4))
        5.0
    """
    # Calculate the difference in x-coordinates
    dx = p1[0] - p2[0]
    # Calculate the difference in y-coordinates
    dy = p1[1] - p2[1]
    # Use the Pythagorean theorem to calculate the straight-line distance
    return math.sqrt(dx**2 + dy**2)

def calculate_route_details(route, packages_dict, shop_loc=(0,0)):
    """
    Calculates the total distance and weight for a single vehicle's delivery route.
    
    This function is used to evaluate a single vehicle's route by:
    - Calculating the total distance traveled (including return to shop)
    - Calculating the total weight of packages carried
    
    Args:
        route (list): List of package IDs in the order they will be delivered
        packages_dict (dict): Dictionary mapping package IDs to their details
        shop_loc (tuple): (x,y) coordinates of the shop. Defaults to (0,0)
        
    Returns:
        tuple: (total_distance, total_weight)
            - total_distance: Total distance traveled in kilometers
            - total_weight: Total weight of packages in kilograms
    """
    # Initialize counters for distance and weight
    distance = 0
    weight = 0
    # Start from the shop location
    last_loc = shop_loc

    # If the route is empty, return zeros
    if not route:
        return 0, 0

    # Process each package in the route
    for pkg_id in route:
        # Get package details from the dictionary
        pkg = packages_dict.get(pkg_id)
        if pkg is None:
            continue  # Skip if package not found
            
        # Get the current delivery location
        current_loc = (pkg['x'], pkg['y'])
        # Add distance from last location to current location
        distance += euclidean_distance(last_loc, current_loc)
        # Add package weight to total
        weight += pkg['weight']
        # Update last location for next iteration
        last_loc = current_loc

    # Add distance back to shop from last delivery point
    distance += euclidean_distance(last_loc, shop_loc)
    return distance, weight

def calculate_solution_cost(solution, config, weight_vehicles=10000, weight_distance=1.0, capacity_penalty=100000):
    """
    Calculates the total cost of a complete delivery solution.
    
    This function evaluates a complete solution by:
    - Counting vehicles used
    - Calculating total distance traveled
    - Checking for constraint violations
    - Applying penalties for invalid solutions
    
    Args:
        solution (list): List of routes, where each route is a list of package IDs
        config (dict): Configuration dictionary containing problem parameters
        weight_vehicles (float): Cost multiplier for each vehicle used
        weight_distance (float): Cost multiplier for distance traveled
        capacity_penalty (float): Penalty for violating vehicle capacity constraints
        
    Returns:
        tuple: (total_cost, num_vehicles_used, total_distance, is_invalid, invalid_reason)
            - total_cost: The calculated cost of the solution
            - num_vehicles_used: Number of vehicles with assigned routes
            - total_distance: Total distance traveled by all vehicles
            - is_invalid: Boolean indicating if solution violates constraints
            - invalid_reason: String describing why solution is invalid (if applicable)
    """
    # Get necessary data from config
    packages_dict = config['packages_dict']
    vehicle_capacities = config['vehicle_capacities']
    shop_loc = config['shop_location']
    
    # Initialize counters and trackers
    num_vehicles_used = 0
    total_distance = 0
    penalty = 0
    assigned_package_ids = set()  # Track which packages are assigned
    invalid_reason = []  # Store reasons for invalid solutions

    # Check if too many vehicles are used
    if len(solution) > config['num_vehicles']:
        # Apply penalty for each extra vehicle
        penalty += capacity_penalty * (len(solution) - config['num_vehicles'])
        invalid_reason.append("Too many vehicles used")

    # Process each route in the solution
    for i, route in enumerate(solution):
        if route:  # If route is not empty
            num_vehicles_used += 1
            # Calculate route details
            route_distance, route_weight = calculate_route_details(route, packages_dict, shop_loc)
            total_distance += route_distance

            # Check vehicle capacity violation
            vehicle_capacity = vehicle_capacities[i % len(vehicle_capacities)]
            if route_weight > vehicle_capacity:
                # Apply penalty proportional to the excess weight
                excess_weight = route_weight - vehicle_capacity
                penalty += capacity_penalty * (1 + excess_weight/vehicle_capacity)
                invalid_reason.append(f"Vehicle {i+1} exceeds capacity: {route_weight:.1f} > {vehicle_capacity:.1f} kg")

            # Track assigned packages
            for pkg_id in route:
                assigned_package_ids.add(pkg_id)

    # Check for unassigned packages
    all_package_ids = set(packages_dict.keys())
    if assigned_package_ids != all_package_ids:
        unassigned = all_package_ids - assigned_package_ids
        penalty += capacity_penalty * len(unassigned)
        invalid_reason.append(f"Unassigned packages: {sorted(unassigned)}")

    # Check priority violations within routes
    priority_penalty = 0
    for route in solution:
        last_priority = None
        for pkg_id in route:
            pkg = packages_dict.get(pkg_id)
            if pkg:
                # Penalize if current package has higher priority than previous
                if last_priority is not None and pkg['priority'] > last_priority:
                    priority_penalty += 2500 * (pkg['priority'] - last_priority)
                last_priority = pkg['priority']
    penalty += priority_penalty

    # Check for priority violations between assigned and unassigned packages
    for assigned_id in assigned_package_ids:
        assigned_priority = packages_dict[assigned_id]['priority']
        for unassigned_id in all_package_ids - assigned_package_ids:
            unassigned_priority = packages_dict[unassigned_id]['priority']
            if unassigned_priority < assigned_priority:
                # Penalize for delivering lower-priority packages while higher-priority ones are unassigned
                penalty += 50000  # Reduced from capacity_penalty (100,000) to 50,000
                invalid_reason.append(
                    f"Priority violation: delivered P{assigned_id} (priority {assigned_priority}) while P{unassigned_id} (priority {unassigned_priority}) is unassigned"
                )

    # Calculate total cost
    cost = (weight_vehicles * num_vehicles_used +
            weight_distance * total_distance +
            penalty)
            
    # Determine if solution is invalid
    is_invalid = penalty > 0
    # Create a string of all invalid reasons
    reason_str = "; ".join(invalid_reason) if is_invalid else ""
    
    return cost, num_vehicles_used, total_distance, is_invalid, reason_str

# --- Visualization ---
# Global plot objects for updating
fig, ax = None, None  # Figure and axes objects for the plot
lines = []  # To store plotted route lines for clearing
texts = []  # To store plotted text labels for clearing
scatter_pkgs = None  # Scatter plot for packages
scatter_shop = None  # Scatter plot for shop location
stats_text_obj = None  # Text object for statistics
colorbar = None  # Colorbar for priority visualization
unassigned_marks = []  # Marks for unassigned packages

def setup_plot(config):
    """
    Initializes the plot figure and axes for visualizing the delivery problem.
    
    This function sets up the visualization environment by:
    - Creating the figure and axes
    - Setting up the grid and boundaries
    - Plotting the shop location
    - Plotting package locations with priority-based coloring
    - Adding labels and legends
    
    Args:
        config (dict): Configuration dictionary containing problem parameters
    """
    global fig, ax, lines, texts, scatter_pkgs, scatter_shop, stats_text_obj, colorbar
    # Create figure only if it doesn't exist
    if fig is None:
        fig, ax = plt.subplots(figsize=(11, 7))
        plt.ion()  # Turn on interactive mode for real-time updates
        fig.show()
    else:
        # Clear previous drawings if figure exists
        ax.cla()  # Clear axes content
        lines = []  # Reset lines list
        texts = []  # Reset text list

    # Set up the basic plot appearance
    ax.set_title('Delivery Route Optimization in Progress...')
    ax.set_xlabel('X Coordinate (km)')
    ax.set_ylabel('Y Coordinate (km)')
    # Set plot boundaries with some padding
    ax.set_xlim(-5, config['grid_size_x'] + 5)
    ax.set_ylim(-5, config['grid_size_y'] + 5)
    ax.set_aspect('equal', adjustable='box')  # Keep aspect ratio equal
    ax.grid(True, linestyle='--', alpha=0.7)  # Add grid lines

    # Plot the shop location
    shop_loc = config['shop_location']
    packages = config['packages']
    # Extract coordinates and priorities for plotting
    dest_x = [p['x'] for p in packages]
    dest_y = [p['y'] for p in packages]
    priorities = [p['priority'] for p in packages]

    # Plot shop as a red square
    scatter_shop = ax.plot(shop_loc[0], shop_loc[1], 'rs', markersize=10, label=f'Shop {shop_loc}')

    # Set up color mapping for package priorities
    cmap = cm.get_cmap('viridis_r')  # Use reversed colormap (higher priority = darker)
    if len(set(priorities)) > 1:
        norm = plt.Normalize(vmin=min(priorities), vmax=max(priorities))
    else:
        norm = plt.Normalize(vmin=1, vmax=5)  # Handle single priority case

    # Plot packages with color based on priority
    scatter_pkgs = ax.scatter(dest_x, dest_y, c=priorities, cmap=cmap, norm=norm, 
                            marker='o', s=60, label='Packages (Color by Priority)', zorder=3)

    # Add labels for each package
    label_offset = 1.2  # Offset for package labels
    for pkg in packages:
        # Create label with package ID, weight, and priority
        label = f"P{pkg['id']}(W:{pkg['weight']:.1f},P:{pkg['priority']})"
        ax.text(pkg['x'] + label_offset, pkg['y'] + label_offset, label, 
                fontsize=7, ha='left', va='bottom', color='darkslategray', zorder=4)

    # Add or update the colorbar for priority visualization
    if colorbar is None and scatter_pkgs:
        colorbar = fig.colorbar(scatter_pkgs, ax=ax, 
                              label='Package Priority (Lower=Higher)', 
                              fraction=0.046, pad=0.04)
    elif colorbar:
        colorbar.update_normal(scatter_pkgs)  # Update if already exists

    # Add legend to the plot
    ax.legend(loc='upper left', fontsize=8)

    # Adjust plot layout to make space for statistics
    plt.subplots_adjust(right=0.70)

def plot_solution(solution, config, iteration_info, cost, num_vehicles_used, total_distance, is_invalid):
    """
    Updates the plot with the current solution's routes and statistics.
    
    This function visualizes the current solution by:
    - Plotting vehicle routes with different colors
    - Showing vehicle capacities
    - Marking unassigned packages
    - Displaying solution statistics
    
    Args:
        solution (list): List of routes, where each route is a list of package IDs
        config (dict): Configuration dictionary containing problem parameters
        iteration_info (str): Information about current iteration/state
        cost (float): Current solution cost
        num_vehicles_used (int): Number of vehicles used
        total_distance (float): Total distance traveled
        is_invalid (bool): Whether the solution violates constraints
    """
    global fig, ax, lines, texts, stats_text_obj, unassigned_marks

    # Check if plot is initialized
    if fig is None or ax is None:
        print("Plot not initialized. Call setup_plot first.")
        return

    # --- Remove old route lines and text labels ---
    for line in lines:
        line.pop(0).remove()  # Remove the line artist
    lines = []  # Clear the list
    for text in texts:
        text.remove()  # Remove the text artist
    texts = []  # Clear the list

    # --- Remove old unassigned marks ---
    for mark in unassigned_marks:
        mark.remove()
    unassigned_marks = []

    # --- Plot new routes ---
    shop_loc = config['shop_location']
    packages_dict = config['packages_dict']
    num_available_vehicles = config['num_vehicles']
    vehicle_capacities = config['vehicle_capacities']
    
    # Generate colors for routes based on number of available vehicles
    route_colors = plt.cm.turbo(np.linspace(0, 1, num_available_vehicles))

    # Plot each route
    for i, route in enumerate(solution):
        if not route: 
            continue  # Skip empty routes

        # Get vehicle details
        assigned_vehicle_index = i % num_available_vehicles
        vehicle_color = route_colors[assigned_vehicle_index]
        capacity = vehicle_capacities[assigned_vehicle_index]
        vehicle_display_index = assigned_vehicle_index + 1

        # Prepare route points (start from shop)
        route_points_x = [shop_loc[0]]
        route_points_y = [shop_loc[1]]
        
        # Add each package location to the route
        for pkg_id in route:
            pkg = packages_dict.get(pkg_id)
            if pkg:
                route_points_x.append(pkg['x'])
                route_points_y.append(pkg['y'])
                
        # Return to shop
        route_points_x.append(shop_loc[0])
        route_points_y.append(shop_loc[1])

        # Plot the route line
        line = ax.plot(route_points_x, route_points_y, marker='.', linestyle='-', 
                      color=vehicle_color, alpha=0.7, linewidth=1.5, zorder=2)
        lines.append(line)

        # --- Add Vehicle Capacity Label ---
        # Get location of first package
        first_pkg_id = route[0]
        first_pkg = packages_dict.get(first_pkg_id)
        if first_pkg:
            first_pkg_loc = (first_pkg['x'], first_pkg['y'])

            # Calculate midpoint of first segment
            mid_x = (shop_loc[0] + first_pkg_loc[0]) / 2
            mid_y = (shop_loc[1] + first_pkg_loc[1]) / 2

            # Calculate perpendicular offset for label placement
            dx = first_pkg_loc[0] - shop_loc[0]
            dy = first_pkg_loc[1] - shop_loc[1]
            dist = math.sqrt(dx**2 + dy**2)
            offset_dist = 2.0  # Distance to offset label
            
            if dist > 1e-6:  # Avoid division by zero
                offset_x = -dy / dist * offset_dist
                offset_y = dx / dist * offset_dist
            else:
                offset_x = offset_dist
                offset_y = 0

            # Position the label
            label_x = mid_x + offset_x
            label_y = mid_y + offset_y

            # Create label with vehicle number and capacity
            label_text = f"V{vehicle_display_index}({capacity:.1f}kg)"
            text_obj = ax.text(label_x, label_y, label_text, fontsize=7, color='black',
                             ha='center', va='center', zorder=5,
                             bbox=dict(boxstyle='round,pad=0.2', fc=vehicle_color, alpha=0.7, ec='none'))
            texts.append(text_obj)

    # --- Mark unassigned packages ---
    # Find all assigned package IDs
    assigned_ids = set()
    for route in solution:
        for pkg_id in route:
            assigned_ids.add(pkg_id)
            
    # Find unassigned packages
    all_ids = set(pkg['id'] for pkg in config['packages'])
    unassigned_ids = all_ids - assigned_ids
    
    # Mark unassigned packages with red X
    for pkg in config['packages']:
        if pkg['id'] in unassigned_ids:
            x_mark, = ax.plot(pkg['x'], pkg['y'], marker='x', color='red', 
                            markersize=8, markeredgewidth=2, zorder=10)
            label_mark = ax.text(pkg['x'], pkg['y'] - 2, "UNASSIGNED", 
                               color='red', fontsize=6, fontweight='bold',
                               ha='center', va='top', zorder=11)
            unassigned_marks.extend([x_mark, label_mark])

    # --- Update Statistics Text ---
    VEHICLE_CAPACITIES = config['vehicle_capacities']
    NUM_PACKAGES = config['num_packages']
    NUM_VEHICLES = config['num_vehicles']

    # Calculate average capacity
    avg_cap = sum(VEHICLE_CAPACITIES) / NUM_VEHICLES if NUM_VEHICLES > 0 else 0
    
    # Format capacity string (handle large number of vehicles)
    if len(VEHICLE_CAPACITIES) > 5:
        capacity_str = ", ".join(str(cap) for cap in VEHICLE_CAPACITIES[:5]) + "..."
    else:
        capacity_str = ", ".join(str(cap) for cap in VEHICLE_CAPACITIES)

    # Determine solution status
    status = "INVALID (Constraints Violated)" if is_invalid else "Valid"

    # Create statistics text
    stats_content = (
        f"--- Status ---\n"
        f"{iteration_info}\n"
        f"Current Best Cost: {cost:.2f}\n"
        f" Vehicles Used: {num_vehicles_used}\n"
        f" Total Distance: {total_distance:.2f} km\n"
        f" Solution Status: {status}\n\n"
        f"--- Config ---\n"
        f"Grid Size: {config['grid_size_x']}x{config['grid_size_y']} km\n"
        f"Avail. Vehicles: {NUM_VEHICLES}\n"
        f"Capacities (kg): {capacity_str}\n"
        f"Avg. Capacity: {avg_cap:.1f} kg\n"
        f"Total Packages: {NUM_PACKAGES}\n"
    )

    # Update statistics text
    if stats_text_obj:
        stats_text_obj.remove()
    stats_text_obj = fig.text(0.73, 0.95, stats_content, ha='left', va='top', 
                             fontsize=8, bbox=dict(boxstyle='round,pad=0.5', 
                             fc='aliceblue', alpha=0.8))

    # Refresh the plot
    fig.canvas.draw_idle()
    fig.canvas.flush_events()
    time.sleep(0.05)  # Small pause to allow plot to render

# --- Simulated Annealing ---
def get_neighbor_solution(current_solution, config):
    """
    Generates a neighboring solution by applying a small random change to the current solution.
    Strictly respects vehicle capacity constraints.
    """
    # Make a copy of the current solution to avoid modifying the original
    new_solution = copy.deepcopy(current_solution)
    
    # Get basic information from the configuration
    total_vehicles = config['num_vehicles']
    all_packages = list(config['packages_dict'].keys())
    vehicle_capacities = config['vehicle_capacities']
    
    # If there are no packages, return the original solution
    if not all_packages:
        return new_solution

    # Choose which type of move to make
    possible_moves = ['move', 'swap', 'reverse']
    chosen_move = random.choice(possible_moves)

    try:
        # --- MOVE OPERATION: Move a package to a different route ---
        if chosen_move == 'move' and len(all_packages) > 0:
            # Step 1: Select a random package to move
            package_to_move = random.choice(all_packages)
            package_weight = config['packages_dict'][package_to_move]['weight']
            
            # Step 2: Find where this package is currently located
            current_route_index = -1
            package_index = -1
            for route_index, route in enumerate(new_solution):
                if package_to_move in route:
                    current_route_index = route_index
                    package_index = route.index(package_to_move)
                    break
            
            # Step 3: Remove the package from its current location
            if current_route_index != -1:
                new_solution[current_route_index].pop(package_index)
            
            # Step 4: Find all possible routes where we can move this package
            possible_routes = []
            for route_index in range(len(new_solution)):
                # Calculate current weight of the route
                current_weight = sum(config['packages_dict'][pid]['weight'] for pid in new_solution[route_index])
                vehicle_capacity = vehicle_capacities[route_index % len(vehicle_capacities)]
                # Only add route if it can accommodate the package
                if current_weight + package_weight <= vehicle_capacity:
                    possible_routes.append(route_index)
            
            # Step 5: Check if we can create a new route
            if len(new_solution) < total_vehicles:
                new_vehicle_capacity = vehicle_capacities[len(new_solution) % len(vehicle_capacities)]
                if new_vehicle_capacity >= package_weight:
                    possible_routes.append(len(new_solution))
            
            # Step 6: If no possible routes, return original solution
            if not possible_routes:
                return current_solution
            
            # Step 7: Choose a target route and insert the package
            target_route = random.choice(possible_routes)
            if target_route == len(new_solution):
                new_solution.append([package_to_move])  # Create new route
            else:
                insert_position = random.randint(0, len(new_solution[target_route]))
                new_solution[target_route].insert(insert_position, package_to_move)

        # --- SWAP OPERATION: Swap two packages between routes ---
        elif chosen_move == 'swap' and len(all_packages) > 1:
            # Step 1: Select two different packages to swap
            package1, package2 = random.sample(all_packages, 2)
            weight1 = config['packages_dict'][package1]['weight']
            weight2 = config['packages_dict'][package2]['weight']
            
            # Step 2: Find where these packages are located
            route1_index = -1
            package1_index = -1
            route2_index = -1
            package2_index = -1
            
            for route_index, route in enumerate(new_solution):
                if package1 in route:
                    route1_index = route_index
                    package1_index = route.index(package1)
                if package2 in route:
                    route2_index = route_index
                    package2_index = route.index(package2)
            
            # Step 3: Only swap if both vehicles can carry the other's package
            if route1_index != -1 and route2_index != -1:
                # Calculate current weights of both routes
                route1_weight = sum(config['packages_dict'][pid]['weight'] for pid in new_solution[route1_index])
                route2_weight = sum(config['packages_dict'][pid]['weight'] for pid in new_solution[route2_index])
                
                vehicle1_capacity = vehicle_capacities[route1_index % len(vehicle_capacities)]
                vehicle2_capacity = vehicle_capacities[route2_index % len(vehicle_capacities)]
                
                # Check if swap would violate capacity constraints
                if (route1_weight - weight1 + weight2 <= vehicle1_capacity and 
                    route2_weight - weight2 + weight1 <= vehicle2_capacity):
                    # Perform the swap
                    new_solution[route1_index][package1_index], new_solution[route2_index][package2_index] = \
                        new_solution[route2_index][package2_index], new_solution[route1_index][package1_index]

        # --- REVERSE OPERATION: Reverse a segment within a route ---
        elif chosen_move == 'reverse':
            # Step 1: Find routes that have at least 2 packages
            routes_with_multiple_packages = []
            for route_index, route in enumerate(new_solution):
                if len(route) > 1:
                    routes_with_multiple_packages.append(route_index)
            
            # Step 2: If we found such routes, choose one and reverse a segment
            if routes_with_multiple_packages:
                chosen_route_index = random.choice(routes_with_multiple_packages)
                route = new_solution[chosen_route_index]
                
                # Step 3: Choose two different positions in the route
                position1, position2 = random.sample(range(len(route)), 2)
                start = min(position1, position2)
                end = max(position1, position2)
                
                # Step 4: Reverse the segment between these positions
                route[start:end+1] = route[start:end+1][::-1]

    except Exception as e:
        print(f"Error in get_neighbor_solution: {e}")
        return current_solution  # Return original on error

    # Remove any empty routes from the solution
    new_solution = [route for route in new_solution if route]
    return new_solution

def simulated_annealing(config, initial_temp, cooling_rate, stop_temp, iter_per_temp, plot_update_freq=50):
    """
    Performs Simulated Annealing optimization to find good delivery routes.
    """
    # Step 1: Get necessary information from the configuration
    packages_dict = config['packages_dict']
    all_packages = list(packages_dict.keys())
    total_vehicles = config['num_vehicles']
    vehicle_capacities = config['vehicle_capacities']
    
    # Step 2: Create initial random solution
    current_solution = [[] for _ in range(total_vehicles)]
    vehicle_weights = [0.0 for _ in range(total_vehicles)]
    
    # Shuffle packages for random assignment
    random_packages = copy.deepcopy(all_packages)
    random.shuffle(random_packages)
    
    # Try to assign packages to vehicles while respecting capacities
    unassigned_packages = []
    for package_id in random_packages:
        package_weight = packages_dict[package_id]['weight']
        assigned = False
        
        # Try to assign to existing vehicles
        for vehicle_index, capacity in enumerate(vehicle_capacities):
            if vehicle_weights[vehicle_index] + package_weight <= capacity:
                current_solution[vehicle_index].append(package_id)
                vehicle_weights[vehicle_index] += package_weight
                assigned = True
                break
        
        # If couldn't assign, add to unassigned list
        if not assigned:
            unassigned_packages.append(package_id)
    
    # Remove empty routes
    current_solution = [route for route in current_solution if route]
    
    # Step 3: Calculate initial solution cost
    current_cost, vehicles_used, total_distance, is_invalid, invalid_reason = calculate_solution_cost(current_solution, config)
    
    # Initialize best solution tracking
    best_solution = copy.deepcopy(current_solution)
    best_cost = current_cost
    best_vehicles_used = vehicles_used
    best_distance = total_distance
    best_invalid = is_invalid
    best_invalid_reason = invalid_reason
    
    # Step 4: Initialize algorithm parameters
    temperature = initial_temp
    iteration_count = 0
    
    # Set up the visualization
    setup_plot(config)
    
    print("Starting Simulated Annealing...")
    if unassigned_packages:
        print(f"Note: {len(unassigned_packages)} packages could not be assigned due to capacity constraints: {unassigned_packages}")
    
    # Step 5: Main optimization loop
    while temperature > stop_temp:
        # Print current status
        if best_invalid and best_invalid_reason:
            reasons = best_invalid_reason.split("; ")
            if len(reasons) > 3:
                status_message = "; ".join(reasons[:3]) + f"; ... ({len(reasons)-3} more)"
            else:
                status_message = best_invalid_reason
            print(f"Temperature: {temperature:.2f}, Best Cost: {best_cost:.2f}, "
                  f"Vehicles Used: {best_vehicles_used}, Distance: {best_distance:.2f} "
                  f"(INVALID: {status_message})")
        else:
            print(f"Temperature: {temperature:.2f}, Best Cost: {best_cost:.2f}, "
                  f"Vehicles Used: {best_vehicles_used}, Distance: {best_distance:.2f}")
        
        # Step 6: Perform iterations at current temperature
        for _ in range(iter_per_temp):
            iteration_count += 1
            
            # Generate and evaluate a neighbor solution
            neighbor_solution = get_neighbor_solution(current_solution, config)
            neighbor_cost, neighbor_vehicles, neighbor_distance, neighbor_invalid, neighbor_reason = \
                calculate_solution_cost(neighbor_solution, config)
            
            # Calculate cost difference
            cost_difference = neighbor_cost - current_cost
            
            # Decide whether to accept the neighbor solution
            if cost_difference < 0 or random.uniform(0, 1) < math.exp(-cost_difference / temperature):
                current_solution = copy.deepcopy(neighbor_solution)
                current_cost = neighbor_cost
            
            # Update best solution if current is better
            if current_cost < best_cost:
                best_solution = copy.deepcopy(current_solution)
                best_cost, best_vehicles_used, best_distance, best_invalid, best_invalid_reason = \
                    calculate_solution_cost(best_solution, config)
            
            # Update visualization periodically
            if iteration_count % plot_update_freq == 0:
                plot_solution(best_solution, config, f"SA Iteration: {iteration_count}", 
                            best_cost, best_vehicles_used, best_distance, best_invalid)
        
        # Step 7: Cool down the temperature
        temperature *= cooling_rate
    
    print("Simulated Annealing Finished.")
    
    # Show final solution
    plot_solution(best_solution, config, "SA Final Solution", 
                 best_cost, best_vehicles_used, best_distance, best_invalid)
    
    return best_solution, best_cost, best_vehicles_used, best_distance

# --- Genetic Algorithm (Simplified) ---

# NOTE: GA for VRP is much more complex than SA due to crossover challenges.
# This is a simplified version focusing on mutation and basic selection.
# A robust GA would need more sophisticated crossover (e.g., Route-Based Crossover with repair)

def generate_initial_population(population_size, config):
    """
    Creates a random initial population of solutions for the Genetic Algorithm.
    Each solution is created using one of four random strategies:
    1. random: Completely random assignment
    2. priority: Sorted by priority
    3. distance: Sorted by distance from depot
    4. weight: Sorted by weight
    """
    population = []
    total_vehicles = config['num_vehicles']
    all_packages = list(config['packages_dict'].keys())
    vehicle_capacities = config['vehicle_capacities']
    shop_loc = config['shop_location']
    
    # Create random solutions
    for _ in range(population_size):
        # Choose a random strategy for this solution
        strategy = random.choice(['random', 'priority', 'distance', 'weight'])
        
        # Initialize empty solution
        solution = [[] for _ in range(total_vehicles)]
        vehicle_weights = [0.0 for _ in range(total_vehicles)]
        
        # Prepare packages based on strategy
        if strategy == 'random':
            packages_to_assign = copy.deepcopy(all_packages)
            random.shuffle(packages_to_assign)
        elif strategy == 'priority':
            packages_to_assign = sorted(all_packages, 
                                     key=lambda x: config['packages_dict'][x]['priority'])
        elif strategy == 'distance':
            packages_to_assign = sorted(all_packages,
                                     key=lambda x: euclidean_distance(shop_loc, 
                                     (config['packages_dict'][x]['x'], 
                                      config['packages_dict'][x]['y'])))
        else:  # weight
            packages_to_assign = sorted(all_packages,
                                     key=lambda x: config['packages_dict'][x]['weight'])
        
        # Assign packages while respecting capacities
        for package_id in packages_to_assign:
            package_weight = config['packages_dict'][package_id]['weight']
            assigned = False
            
            # Try to assign to existing vehicles
            for vehicle_index, capacity in enumerate(vehicle_capacities):
                if vehicle_weights[vehicle_index] + package_weight <= capacity:
                    solution[vehicle_index].append(package_id)
                    vehicle_weights[vehicle_index] += package_weight
                    assigned = True
                    break
            
            # If couldn't assign, try to create a new route if possible
            if not assigned and len(solution) < total_vehicles:
                new_vehicle_capacity = vehicle_capacities[len(solution) % len(vehicle_capacities)]
                if new_vehicle_capacity >= package_weight:
                    solution.append([package_id])
                    assigned = True
        
        # Remove empty routes
        solution = [route for route in solution if route]
        population.append(solution)
    
    return population

def fitness_proportionate_selection(population, costs):
    """
    Selects a solution from the population based on fitness.
    
    This function uses fitness-proportionate selection (roulette wheel selection):
    1. Converts costs to fitness values (lower cost = higher fitness)
    2. Calculates selection probabilities based on fitness
    3. Randomly selects a solution based on these probabilities
    
    Args:
        population (list): List of solutions
        costs (list): List of costs corresponding to each solution
        
    Returns:
        list: A single solution selected from the population
    """
    # Step 1: Convert costs to fitness values
    # Add small number to avoid division by zero
    epsilon = 1e-6
    fitness_values = [1.0 / (cost + epsilon) for cost in costs]
    
    # Step 2: Calculate total fitness
    total_fitness = sum(fitness_values)
    
    # Step 3: Calculate selection probabilities
    probabilities = [fitness / total_fitness for fitness in fitness_values]
    
    # Step 4: Select one solution based on probabilities
    selected_solution = random.choices(population, weights=probabilities, k=1)[0]
    return selected_solution

def route_based_crossover(parent1, parent2, config):
    """
    Creates a child solution by combining routes from two parent solutions.
    
    This function implements route-based crossover:
    1. Randomly selects some routes from parent1
    2. Fills remaining routes from parent2
    3. Handles any unassigned packages
    
    Args:
        parent1 (list): First parent solution
        parent2 (list): Second parent solution
        config (dict): Configuration dictionary containing problem parameters
        
    Returns:
        list: A new child solution created from the parents
    """
    # Get basic information from the configuration
    total_vehicles = config['num_vehicles']
    vehicle_capacities = config['vehicle_capacities']
    packages_dict = config['packages_dict']
    all_packages = set(packages_dict.keys())
    
    # Step 1: Initialize empty child solution
    child = [[] for _ in range(total_vehicles)]
    assigned_packages = set()
    
    # Step 2: Randomly select routes from parent1 to copy
    routes_from_parent1 = random.sample(range(len(parent1)), k=random.randint(1, len(parent1)))
    for route_index in routes_from_parent1:
        if route_index < total_vehicles:
            for package_id in parent1[route_index]:
                child[route_index].append(package_id)
                assigned_packages.add(package_id)
    
    # Step 3: Fill remaining routes from parent2
    for route_index in range(len(parent2)):
        if route_index < total_vehicles:
            for package_id in parent2[route_index]:
                if package_id not in assigned_packages:
                    # Check if adding this package would exceed capacity
                    current_weight = sum(packages_dict[pid]['weight'] for pid in child[route_index])
                    package_weight = packages_dict[package_id]['weight']
                    if current_weight + package_weight <= vehicle_capacities[route_index]:
                        child[route_index].append(package_id)
                        assigned_packages.add(package_id)
    
    # Step 4: Assign any unassigned packages to feasible vehicles
    unassigned_packages = all_packages - assigned_packages
    for package_id in unassigned_packages:
        package_weight = packages_dict[package_id]['weight']
        for vehicle_index in range(total_vehicles):
            current_weight = sum(packages_dict[pid]['weight'] for pid in child[vehicle_index])
            if current_weight + package_weight <= vehicle_capacities[vehicle_index]:
                child[vehicle_index].append(package_id)
                assigned_packages.add(package_id)
                break
    
    # Step 5: Remove empty routes
    child = [route for route in child if route]
    return child

def improved_repair_solution(solution, config):
    """
    Tries to assign all unassigned packages, possibly by removing lower-priority packages.
    """
    packages_dict = config['packages_dict']
    vehicle_capacities = config['vehicle_capacities']
    total_vehicles = config['num_vehicles']

    # Flatten all assigned package IDs
    assigned = set(pkg_id for route in solution for pkg_id in route)
    all_packages = set(packages_dict.keys())
    unassigned = list(all_packages - assigned)

    # Ensure solution has a route for each vehicle
    while len(solution) < total_vehicles:
        solution.append([])

    # Calculate current weights per vehicle
    vehicle_weights = [sum(packages_dict[pkg_id]['weight'] for pkg_id in route) for route in solution]

    # Try to assign each unassigned package
    for pkg_id in unassigned:
        pkg_weight = packages_dict[pkg_id]['weight']
        pkg_priority = packages_dict[pkg_id]['priority']
        assigned_flag = False
        # Try to fit directly
        for v_idx in range(total_vehicles):
            if vehicle_weights[v_idx] + pkg_weight <= vehicle_capacities[v_idx]:
                solution[v_idx].append(pkg_id)
                vehicle_weights[v_idx] += pkg_weight
                assigned_flag = True
                break
        if not assigned_flag:
            # Try to swap with a lower-priority package
            for v_idx in range(total_vehicles):
                for assigned_pkg in solution[v_idx]:
                    assigned_priority = packages_dict[assigned_pkg]['priority']
                    assigned_weight = packages_dict[assigned_pkg]['weight']
                    # Only swap if the assigned package has lower priority and swapping makes room
                    if assigned_priority > pkg_priority and vehicle_weights[v_idx] - assigned_weight + pkg_weight <= vehicle_capacities[v_idx]:
                        # Swap
                        solution[v_idx].remove(assigned_pkg)
                        solution[v_idx].append(pkg_id)
                        vehicle_weights[v_idx] = vehicle_weights[v_idx] - assigned_weight + pkg_weight
                        unassigned.append(assigned_pkg)  # Now try to assign the removed package
                        assigned_flag = True
                        break
                if assigned_flag:
                    break

    # Remove empty routes (optional)
    solution = [route for route in solution if route]
    return solution

def genetic_algorithm(config, population_size, mutation_rate, generations, plot_update_freq=5):
    """
    Performs Genetic Algorithm optimization to find good delivery routes.
    
    This function implements a Genetic Algorithm:
    1. Creates initial population
    2. Evaluates solutions
    3. Selects parents
    4. Creates new solutions through crossover and mutation
    5. Repeats for multiple generations
    
    Args:
        config (dict): Configuration dictionary containing problem parameters
        population_size (int): Number of solutions in each generation
        mutation_rate (float): Probability of mutating a solution
        generations (int): Number of generations to run
        plot_update_freq (int): How often to update the visualization
        
    Returns:
        tuple: (best_solution, best_cost, best_vehicles_used, best_distance)
            - best_solution: The best solution found
            - best_cost: Cost of the best solution
            - best_vehicles_used: Number of vehicles used in best solution
            - best_distance: Total distance traveled in best solution
    """
    # Step 1: Create initial population
    population = generate_initial_population(population_size, config)
    
    # Initialize tracking of best solution
    best_solution = None
    best_cost = float('inf')
    best_vehicles_used = -1
    best_distance = -1
    best_invalid = True
    
    # Set up the visualization
    setup_plot(config)
    
    print("Starting Genetic Algorithm...")
    
    # Step 2: Main evolution loop
    for generation in range(generations):
        # Step 3: Calculate costs for current population
        costs = []
        vehicles_used_list = []
        distances_list = []
        invalid_list = []
        current_best_cost = float('inf')
        
        for solution in population:
            cost, vehicles_used, distance, is_invalid, invalid_reason = calculate_solution_cost(solution, config)
            costs.append(cost)
            vehicles_used_list.append(vehicles_used)
            distances_list.append(distance)
            invalid_list.append(is_invalid)
            
            # Update best solution if current is better
            if cost < best_cost:
                best_cost = cost
                best_solution = copy.deepcopy(solution)
                best_vehicles_used = vehicles_used
                best_distance = distance
                best_invalid = is_invalid
                best_invalid_reason = invalid_reason
            
            if cost < current_best_cost:
                current_best_cost = cost
        
        # Step 4: Print current status
        if best_invalid and best_invalid_reason:
            print(f"Generation: {generation+1}/{generations}, Best Cost: {best_cost:.2f}, "
                  f"Vehicles Used: {best_vehicles_used}, Distance: {best_distance:.2f} "
                  f"(INVALID: {best_invalid_reason})")
        else:
            print(f"Generation: {generation+1}/{generations}, Best Cost: {best_cost:.2f}, "
                  f"Vehicles Used: {best_vehicles_used}, Distance: {best_distance:.2f}")
        
        # Step 5: Update visualization periodically
        if generation % plot_update_freq == 0 or generation == generations - 1:
            iteration_info = f"GA Generation: {generation + 1}"
            plot_solution(best_solution, config, iteration_info, 
                         best_cost, best_vehicles_used, best_distance, best_invalid)
        
        # Step 6: Select parents for next generation
        selected_parents = []
        for _ in range(population_size):
            parent1 = fitness_proportionate_selection(population, costs)
            parent2 = fitness_proportionate_selection(population, costs)
            selected_parents.append((parent1, parent2))
        
        # Step 7: Create next generation
        next_population = []
        for parent1, parent2 in selected_parents:
            # Create child through crossover
            child = route_based_crossover(parent1, parent2, config)
            
            # Apply mutation with given probability
            if random.random() < mutation_rate:
                child = get_neighbor_solution(child, config)
            
            # --- REPAIR STEP ---
            child = improved_repair_solution(child, config)
            
            next_population.append(child)
        
        # Update population for next generation
        population = next_population
    
    print("Genetic Algorithm Finished.")
    
    # Show final solution
    plot_solution(best_solution, config, "GA Final Solution", 
                 best_cost, best_vehicles_used, best_distance, best_invalid)
    
    return best_solution, best_cost, best_vehicles_used, best_distance


# --- Main Execution ---
if __name__ == "__main__":
    config_filename = "delivery_config.txt"

    # Create default config if it doesn't exist
    if not os.path.exists(config_filename):
        print(f"'{config_filename}' not found. Generating a default one...")
        try:
            with open(config_filename, 'w') as f:
                 f.write("""# Input Configuration for Delivery Problem V1.1
# --- General Settings ---
GRID_SIZE_X: 100
GRID_SIZE_Y: 100
# Shop Location is fixed at (0,0)
# --- Vehicle Configuration ---
NUM_VEHICLES: 3
# Vehicle Capacities (kg)
50.0
60.0
50.0
# --- Package Configuration ---
NUM_PACKAGES: 15
# Format: ID  Dest_X  Dest_Y  Weight  Priority
1   15.5  75.1  8.5   1
2   80.0  25.3  12.0  3
3   45.9  45.9  15.0  2
4   10.1  90.8  5.5   1
5   92.3  60.4  12.8  4
6   5.5   5.5   20.0  5
7   50.0  95.0  7.2   2
8   70.7  30.3  9.9   3
9   33.0  66.0  11.0  1
10  88.8  88.8  6.5   4
11  22.2  18.9  14.1  3
12  65.0  55.0  9.0   2
13  95.0  10.0  7.7   5
14  30.0  30.0  13.3  1
15  55.0  78.0  4.9   4
""")
            print("Default 'delivery_config.txt' created (V1.1 format).")
        except IOError as e: print(f"Error creating default config file: {e}"); exit()

    # --- Parse Configuration ---
    config = parse_config_file(config_filename)
    if not config:
        print("Exiting due to configuration errors.")
        exit()

    # --- Check for overcapacity packages ---
    max_vehicle_capacity = max(config['vehicle_capacities'])
    overcap_pkgs = [pkg for pkg in config['packages'] if pkg['weight'] > max_vehicle_capacity]
    if overcap_pkgs:
        print("Note: The following packages exceed all vehicle capacities and will be marked as unassigned:")
        for pkg in overcap_pkgs:
            print(f"  Package ID {pkg['id']}: Weight {pkg['weight']} kg (max vehicle capacity: {max_vehicle_capacity} kg)")

    # --- Algorithm Parameters (Get user input or set defaults) ---
    print("\n--- Select Algorithm Parameters ---")

    # SA Parameters
    sa_initial_temp = 1000 # Fixed
    sa_stop_temp = 1       # Fixed
    sa_iter_per_temp = 100 # Fixed
    while True:
        try:
            sa_cooling_rate = float(input("Enter SA Cooling Rate (e.g., 0.90 to 0.99): "))
            if 0.90 <= sa_cooling_rate <= 0.99: break
            else: print("Value must be between 0.90 and 0.99.")
        except ValueError: print("Invalid input.")

    # GA Parameters
    ga_generations = 500 # Fixed
    while True:
        try:
            ga_pop_size = int(input("Enter GA Population Size (e.g., 50 to 100): "))
            if 50 <= ga_pop_size <= 100: break
            else: print("Value must be between 50 and 100.")
        except ValueError: print("Invalid input.")
    while True:
        try:
            ga_mutation_rate = float(input("Enter GA Mutation Rate (e.g., 0.01 to 0.1): "))
            if 0.01 <= ga_mutation_rate <= 0.1: break
            else: print("Value must be between 0.01 and 0.1.")
        except ValueError: print("Invalid input.")

    # --- Choose Algorithm to Run ---
    while True:
        algo_choice = input("Run Simulated Annealing (SA) or Genetic Algorithm (GA)? Enter SA or GA: ").upper()
        if algo_choice in ["SA", "GA"]:
            break
        else:
            print("Invalid choice. Please enter SA or GA.")

    # --- Run Selected Algorithm ---
    if algo_choice == "SA":
        start_time = time.time()
        final_solution_sa, final_cost_sa, final_v_sa, final_d_sa = simulated_annealing(
            config, sa_initial_temp, sa_cooling_rate, sa_stop_temp, sa_iter_per_temp, plot_update_freq=50
        )
        elapsed = time.time() - start_time
        print("\n--- SA Final Result ---")
        print(f"Best Solution Found: {final_solution_sa}")
        print(f"Best Cost: {final_cost_sa:.2f}")
        print(f"Vehicles Used: {final_v_sa}")
        print(f"Total Distance: {final_d_sa:.2f} km")
        print(f"Computation Time: {elapsed:.2f} seconds")

    elif algo_choice == "GA":
        start_time = time.time()
        final_solution_ga, final_cost_ga, final_v_ga, final_d_ga = genetic_algorithm(
            config, ga_pop_size, ga_mutation_rate, ga_generations, plot_update_freq=5
        )
        elapsed = time.time() - start_time
        print("\n--- GA Final Result ---")
        print(f"Best Solution Found: {final_solution_ga}")
        print(f"Best Cost: {final_cost_ga:.2f}")
        print(f"Vehicles Used: {final_v_ga}")
        print(f"Total Distance: {final_d_ga:.2f} km")
        print(f"Computation Time: {elapsed:.2f} seconds")

    # Check for unassigned packages
    assigned_ids = set()
    if algo_choice == "SA":
        for route in final_solution_sa:
            for pkg_id in route:
                assigned_ids.add(pkg_id)
    else:
        for route in final_solution_ga:
            for pkg_id in route:
                assigned_ids.add(pkg_id)
    all_ids = set(pkg['id'] for pkg in config['packages'])
    unassigned = all_ids - assigned_ids
    if unassigned:
        print("\nUnassigned packages:")
        for pkg_id in sorted(unassigned):
            pkg = config['packages_dict'][pkg_id]
            if pkg['weight'] > max_vehicle_capacity:
                print(f"  Package ID {pkg_id}: Weight {pkg['weight']} kg (exceeds max vehicle capacity: {max_vehicle_capacity} kg)")
            else:
                print(f"  Package ID {pkg_id}: Weight {pkg['weight']} kg (could not be assigned due to capacity constraints)")
    else:
        print("\nAll packages assigned successfully.")

    print("\n--- Package Assignment by Vehicle ---")
    final_solution = final_solution_sa if algo_choice == "SA" else final_solution_ga
    for idx, route in enumerate(final_solution):
        if route:
            print(f"Vehicle {idx+1} (capacity {config['vehicle_capacities'][idx]} kg): delivers packages {route}")
        else:
            print(f"Vehicle {idx+1} (capacity {config['vehicle_capacities'][idx]} kg): delivers no packages")

    print("\nExecution finished. Close the plot window to exit.")
    plt.ioff()  # Turn off interactive mode so plt.show() blocks
    plt.show()  # This will now keep the window open until you close it
    
    
 