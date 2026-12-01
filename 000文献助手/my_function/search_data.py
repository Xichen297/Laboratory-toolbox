SEARCH_GROUPS = {

    # =========================================================
    # 01. Low-Altitude Wireless Networks
    # 低空无线网络背景
    # =========================================================
    "LOW ALTITUDE": [
        ('"low-altitude wireless networks"', "low_altitude_wireless"),
        ('"low-altitude networks" AND wireless', "low_altitude_networks"),
        ('"low-altitude communication"', "low_altitude_communication"),
        ('"low-altitude wireless communication"', "low_altitude_wireless_communication"),
        ('"aerial wireless networks"', "aerial_wireless_networks"),
        ('"UAV-assisted wireless networks"', "uav_assisted_wireless"),
        ('"UAV-enabled wireless networks"', "uav_enabled_wireless"),
        ('"UAV communication networks"', "uav_communication_networks"),
        ('"aerial access points"', "aerial_access_points"),
        ('"UAV access points"', "uav_access_points"),
    ],


    # =========================================================
    # 02. Cell-Free Massive MIMO
    # Cell-Free 基础理论
    # =========================================================
    "CELL-FREE": [
        ('"cell-free massive MIMO"', "cell_free_massive_mimo"),
        ('"cell-free MIMO"', "cell_free_mimo"),
        ('"cell-free networks" AND MIMO', "cell_free_networks_mimo"),
        ('"cell-free wireless networks"', "cell_free_wireless"),
        ('"cell-free communication"', "cell_free_communication"),
        ('"cell-free massive MIMO" AND optimization', "cell_free_optimization"),
        ('"cell-free massive MIMO" AND "spectral efficiency"', "cell_free_spectral_efficiency"),
        ('"cell-free massive MIMO" AND "rate"', "cell_free_rate"),
    ],


    # =========================================================
    # 03. User-Centric Cell-Free
    # 用户中心思想
    # =========================================================
    "USER-CENTRIC": [
        ('"user-centric cell-free"', "user_centric_cell_free"),
        ('"user-centric cell-free massive MIMO"', "user_centric_cf_mimo"),
        ('"user-centric network" AND "cell-free"', "user_centric_network_cell_free"),
        ('"user-centric cell-free" AND association', "user_centric_association"),
        ('"user-centric cell-free" AND "AP selection"', "user_centric_ap_selection"),
        ('"user-centric" AND "cell-free massive MIMO"', "user_centric_cf_mimo_general"),
        ('"user-centric clustering" AND "cell-free"', "user_centric_clustering"),
        ('"user-centric" AND "access point selection"', "user_centric_ap"),
        ('"user-centric" AND "user association" AND wireless', "user_centric_association_wireless"),
    ],


    # =========================================================
    # 04. UAV / Aerial Cell-Free
    # 低空 + Cell-Free 核心方向
    # =========================================================
    "UAV CELL-FREE": [
        ('"cell-free massive MIMO" AND UAV', "cell_free_mimo_uav"),
        ('"UAV-assisted cell-free massive MIMO"', "uav_assisted_cell_free"),
        ('"UAV-enabled cell-free massive MIMO"', "uav_enabled_cell_free"),
        ('"UAV-based cell-free massive MIMO"', "uav_based_cell_free"),
        ('"UAV cell-free massive MIMO"', "uav_cell_free_mimo"),
        ('"aerial cell-free massive MIMO"', "aerial_cell_free"),
        ('"aerial-assisted cell-free massive MIMO"', "aerial_assisted_cell_free"),
        ('"air-ground" AND "cell-free massive MIMO"', "air_ground_cell_free"),
        ('"air-ground integrated" AND "cell-free"', "air_ground_integrated_cell_free"),
        ('"low-altitude" AND "cell-free massive MIMO"', "low_altitude_cell_free"),
        ('"UAV access point" AND "cell-free"', "uav_ap_cell_free"),
        ('"aerial access point" AND "cell-free"', "aerial_ap_cell_free"),
    ],


    # =========================================================
    # 05. Fronthaul
    # 有限前传：有线 + 无线
    # =========================================================
    "FRONTHAUL": [

        # ---------- Cell-Free + Fronthaul ----------
        ('"fronthaul" AND "cell-free massive MIMO"', "fronthaul_cell_free"),
        ('"fronthaul" AND "cell-free"', "fronthaul_cell_free_general"),

        # ---------- 有限前传 ----------
        ('"limited fronthaul" AND "cell-free"', "limited_fronthaul_cell_free"),
        ('"limited fronthaul capacity" AND "cell-free"', "limited_fronthaul_capacity"),
        ('"finite fronthaul" AND "cell-free"', "finite_fronthaul_cell_free"),
        ('"finite fronthaul capacity" AND "cell-free"', "finite_fronthaul_capacity"),
        ('"fronthaul capacity constraints" AND "cell-free"', "fronthaul_capacity_constraints"),
        ('"fronthaul capacity limitation" AND "cell-free"', "fronthaul_capacity_limitation"),

        # ---------- 有线前传 ----------
        ('"wired fronthaul" AND "cell-free"', "wired_fronthaul_cell_free"),
        ('"wired fronthaul" AND "cell-free massive MIMO"', "wired_fronthaul_cf_mimo"),
        ('"fiber fronthaul" AND "cell-free"', "fiber_fronthaul_cell_free"),
        ('"optical fronthaul" AND "cell-free"', "optical_fronthaul_cell_free"),
        ('"wireline fronthaul" AND "cell-free"', "wireline_fronthaul_cell_free"),

        # ---------- 无线前传 ----------
        ('"wireless fronthaul" AND "cell-free"', "wireless_fronthaul_cell_free"),
        ('"wireless fronthaul" AND "cell-free massive MIMO"', "wireless_fronthaul_cf_mimo"),
        ('"wireless fronthaul" AND UAV', "wireless_fronthaul_uav"),
        ('"wireless fronthaul" AND "UAV-AP"', "wireless_fronthaul_uav_ap"),

        # ---------- 前传资源 ----------
        ('"fronthaul capacity" AND "cell-free massive MIMO"', "fronthaul_capacity_cf"),
        ('"fronthaul bandwidth" AND "cell-free"', "fronthaul_bandwidth_cell_free"),
        ('"fronthaul bandwidth allocation" AND wireless', "fronthaul_bandwidth_allocation"),
        ('"fronthaul resource allocation" AND "cell-free"', "fronthaul_resource_allocation"),
    ],


    # =========================================================
    # 06. Resource Allocation / Optimization
    # 资源分配与优化
    # =========================================================
    "RESOURCE ALLOCATION": [

        # ---------- 总体资源优化 ----------
        ('"resource allocation" AND "cell-free massive MIMO"',
         "resource_allocation_cell_free"),

        ('"resource optimization" AND "cell-free massive MIMO"',
         "resource_optimization_cell_free"),

        ('"joint resource allocation" AND "cell-free"',
         "joint_resource_allocation_cell_free"),

        ('"resource allocation" AND UAV AND "cell-free"',
         "resource_allocation_uav_cell_free"),

        # ---------- Power ----------
        ('"power allocation" AND "cell-free massive MIMO"',
         "power_allocation_cell_free"),

        ('"power control" AND "cell-free massive MIMO"',
         "power_control_cell_free"),

        ('"power optimization" AND "cell-free massive MIMO"',
         "power_optimization_cell_free"),

        ('"UAV power allocation" AND wireless',
         "uav_power_allocation"),

        # ---------- Association ----------
        ('"user association" AND "cell-free massive MIMO"',
         "user_association_cell_free"),

        ('"user association" AND UAV AND "cell-free"',
         "user_association_uav_cell_free"),

        ('"AP selection" AND "cell-free massive MIMO"',
         "ap_selection_cell_free"),

        # ---------- Bandwidth ----------
        ('"bandwidth allocation" AND "cell-free"',
         "bandwidth_allocation_cell_free"),

        ('"bandwidth allocation" AND UAV AND wireless',
         "bandwidth_allocation_uav"),

        # ---------- Joint Optimization ----------
        ('"joint power and bandwidth allocation" AND wireless',
         "joint_power_bandwidth_wireless"),

        ('"joint power and bandwidth allocation" AND UAV',
         "joint_power_bandwidth_uav"),

        ('"joint optimization" AND UAV AND "cell-free"',
         "joint_optimization_uav_cell_free"),

        ('"joint optimization" AND fronthaul AND wireless',
         "joint_optimization_fronthaul"),
    ],


    # =========================================================
    # 07. GNN / Learning-based Wireless Optimization
    # 从传统优化过渡到 GNN
    # =========================================================
    "GNN WIRELESS": [

        ('"deep learning" AND wireless resource allocation',
         "deep_learning_wireless_resource"),

        ('"deep learning" AND "cell-free massive MIMO"',
         "deep_learning_cell_free"),

        ('"learning-based optimization" AND wireless networks',
         "learning_based_wireless"),

        ('"learning-based resource allocation" AND wireless',
         "learning_resource_allocation_wireless"),

        ('"graph neural network" AND wireless resource allocation',
         "gnn_wireless_resource"),

        ('"graph neural network" AND "cell-free massive MIMO"',
         "gnn_cell_free"),

        ('"graph neural network" AND wireless optimization',
         "gnn_wireless_optimization"),

        ('"graph learning" AND wireless network optimization',
         "graph_learning_wireless"),

        ('"GNN" AND power control AND wireless',
         "gnn_power_control"),

        ('"GNN" AND resource allocation AND wireless',
         "gnn_resource_allocation"),
    ],


    # =========================================================
    # 08. Generative / Diffusion Models
    # 生成式模型 → 扩散模型
    # =========================================================
    "GENERATIVE DIFFUSION": [

        # ---------- Generative Model ----------
        ('"generative models" AND wireless resource allocation',
         "generative_wireless_resource"),

        ('"generative model" AND wireless network optimization',
         "generative_wireless_optimization"),

        ('"deep generative models" AND wireless networks',
         "deep_generative_wireless"),

        ('"generative AI" AND wireless resource allocation',
         "generative_ai_wireless"),

        ('"generative model" AND wireless communication',
         "generative_wireless_communication"),

        # ---------- Diffusion ----------
        ('"diffusion models" AND wireless resource allocation',
         "diffusion_wireless_resource"),

        ('"diffusion model" AND wireless network optimization',
         "diffusion_wireless_optimization"),

        ('"diffusion models" AND wireless networks',
         "diffusion_wireless_networks"),

        ('"diffusion model" AND wireless communication',
         "diffusion_wireless_communication"),

        ('"diffusion model" AND UAV wireless',
         "diffusion_uav_wireless"),

        ('"diffusion model" AND network optimization',
         "diffusion_network_optimization"),

        ('"diffusion model" AND resource allocation',
         "diffusion_resource_allocation"),
    ],
}