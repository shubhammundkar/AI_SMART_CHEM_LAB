/**
 * SmartChem Lab - 3D Digital Twin Visual Layer (Three.js)
 * Implements high-fidelity WebGL 3D virtual chemistry laboratory.
 * Features:
 * - 8 distinct procedural laboratory equipment station models
 * - Photorealistic materials, dynamic status glows, animated impellers/bubbles
 * - Lab environment: epoxy floor, precision grid, benchtops, decorative fume hood
 * - OrbitControls with damping, smooth camera lerping, and idle auto-rotation
 * - Emergency fault beacons, raycast click-to-select, and resize/visibility pausing
 */

const Twin3D = (() => {
  let container = null;
  let scene = null;
  let camera = null;
  let renderer = null;
  let controls = null;
  let animId = null;
  let isRunning = false;
  let onSelectCallback = null;

  // Station mapping
  const stations = {}; // keyed by equipment_id
  let selectedEquipmentId = "EQ-LAB-01";

  // Raycasting
  const raycaster = new THREE.Raycaster();
  const mouse = new THREE.Vector2();
  let isDragging = false;
  let pointerDownPos = { x: 0, y: 0 };

  // Idle timer for auto-rotate
  let idleTimer = null;
  let targetCameraPos = null;
  let targetControlsLookAt = null;

  // Equipment layout coordinates (client-side positioning) matching DB catalog
  const EQUIPMENT_LAYOUT = {
    "EQ-LAB-01": { x: -7.5, y: 1.6, z: 0.0, label: "Jacketed Reactor Alpha" },
    "EQ-LAB-02": { x: -4.5, y: 1.6, z: 0.0, label: "Microreactor Beta" },
    "EQ-LAB-03": { x: -1.5, y: 1.6, z: 0.0, label: "Continuous Flow Unit Gamma" },
    "EQ-LAB-04": { x: 1.5, y: 1.6, z: 0.0, label: "Glass-Lined Stirred Tank Delta" },
    "EQ-LAB-05": { x: 4.5, y: 1.6, z: 0.0, label: "Photochemical LED Reactor Epsilon" },
    "EQ-LAB-06": { x: 7.5, y: 1.6, z: 0.0, label: "Continuous Stirred Tank Zeta" },
    "EQ-LAB-07": { x: 10.5, y: 0.0, z: -4.5, label: "Packed Bed Reaction Column Eta" },
    "EQ-LAB-08": { x: -10.5, y: 0.0, z: -4.5, label: "Batch Crystallizer Theta" }
  };

  // Status Colors
  const STATUS_COLORS = {
    RUNNING: 0x3b82f6,      // Active Blue
    IDLE: 0x10b981,         // Healthy Green
    NORMAL: 0x10b981,
    HEALTHY: 0x10b981,
    MAINTENANCE_DUE: 0xf59e0b, // Warning Amber
    WARNING: 0xf59e0b,
    CRITICAL: 0xef4444,     // Critical Red
    ERROR: 0xef4444,
    FAULT: 0xef4444
  };

  function isWebGLSupported() {
    try {
      const canvas = document.createElement("canvas");
      return !!(window.WebGLRenderingContext && (canvas.getContext("webgl") || canvas.getContext("experimental-webgl")));
    } catch (e) {
      return false;
    }
  }

  function init(targetContainer, onSelect) {
    if (!isWebGLSupported() || typeof THREE === "undefined") {
      console.warn("[Twin3D] WebGL or Three.js unavailable. Using fallback view.");
      return false;
    }

    container = targetContainer;
    onSelectCallback = onSelect;

    // Clear existing DOM contents inside container
    container.innerHTML = "";

    const width = container.clientWidth || 800;
    const height = container.clientHeight || 560;

    // 1. Scene
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf1f5f9);
    scene.fog = new THREE.FogExp2(0xf1f5f9, 0.018);

    // 2. Camera
    camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.set(0, 14, 18);

    // 3. Renderer
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: "high-performance" });
    } catch (e) {
      console.warn("[Twin3D] Renderer creation failed:", e);
      return false;
    }

    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    container.appendChild(renderer.domElement);

    // 4. OrbitControls
    if (typeof THREE.OrbitControls !== "undefined") {
      controls = new THREE.OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.dampingFactor = 0.05;
      controls.maxPolarAngle = Math.PI / 2 - 0.06; // Prevent floor clipping
      controls.minDistance = 4;
      controls.maxDistance = 35;
      controls.target.set(0, 1.5, 0);

      controls.addEventListener("start", () => {
        controls.autoRotate = false;
        resetIdleTimer();
      });
      controls.addEventListener("end", resetIdleTimer);
      resetIdleTimer();
    }

    // 5. Lighting
    buildLighting();

    // 6. Environment (Floor, Lab Benches, Fume Hood)
    buildEnvironment();

    // 7. Event Listeners
    setupEvents();

    isRunning = true;
    animate();

    return true;
  }

  function resetIdleTimer() {
    if (idleTimer) clearTimeout(idleTimer);
    if (selectedEquipmentId) {
      if (controls) controls.autoRotate = false;
      return;
    }
    idleTimer = setTimeout(() => {
      if (controls && !selectedEquipmentId) {
        controls.autoRotate = true;
        controls.autoRotateSpeed = 0.5;
      }
    }, 10000); // 10s idle
  }

  function buildLighting() {
    // Ambient light
    const ambient = new THREE.AmbientLight(0xffffff, 0.72);
    scene.add(ambient);

    // Main Overhead Key Light
    const keyLight = new THREE.DirectionalLight(0xffffff, 0.85);
    keyLight.position.set(10, 22, 14);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.width = 1024;
    keyLight.shadow.mapSize.height = 1024;
    keyLight.shadow.camera.near = 5;
    keyLight.shadow.camera.far = 40;
    keyLight.shadow.camera.left = -16;
    keyLight.shadow.camera.right = 16;
    keyLight.shadow.camera.top = 16;
    keyLight.shadow.camera.bottom = -16;
    keyLight.shadow.bias = -0.001;
    scene.add(keyLight);

    // Soft Blue Fill Light
    const fillLight = new THREE.DirectionalLight(0x93c5fd, 0.35);
    fillLight.position.set(-14, 15, -10);
    scene.add(fillLight);
  }

  function buildEnvironment() {
    // Lab Floor
    const floorGeo = new THREE.PlaneGeometry(36, 26);
    const floorMat = new THREE.MeshStandardMaterial({
      color: 0xe2e8f0,
      roughness: 0.28,
      metalness: 0.12
    });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = 0;
    floor.receiveShadow = true;
    scene.add(floor);

    // Floor Grid
    const grid = new THREE.GridHelper(30, 30, 0xcfd8dc, 0xe2e8f0);
    grid.position.y = 0.005;
    scene.add(grid);

    // Decorative Back Wall
    const wallGeo = new THREE.PlaneGeometry(36, 9);
    const wallMat = new THREE.MeshStandardMaterial({
      color: 0xdbeafe,
      roughness: 0.5,
      metalness: 0.05
    });
    const backWall = new THREE.Mesh(wallGeo, wallMat);
    backWall.position.set(0, 4.5, -11.0);
    backWall.receiveShadow = true;
    scene.add(backWall);

    // Side Wall Left
    const wallLeft = new THREE.Mesh(new THREE.PlaneGeometry(26, 9), wallMat);
    wallLeft.rotation.y = Math.PI / 2;
    wallLeft.position.set(-17.0, 4.5, 0);
    scene.add(wallLeft);

    // Side Wall Right
    const wallRight = new THREE.Mesh(new THREE.PlaneGeometry(26, 9), wallMat);
    wallRight.rotation.y = -Math.PI / 2;
    wallRight.position.set(17.0, 4.5, 0);
    scene.add(wallRight);

    // Bench 1 (Left Bench for EQ-LAB-01, 02, 03)
    buildLabBench(-4.5, 0);

    // Bench 2 (Right Bench for EQ-LAB-04, 05, 06)
    buildLabBench(4.5, 0);

    // Decorative Fume Hood Structure along back wall
    buildDecorativeFumeHood(0, -9.8);
  }

  function buildLabBench(x, z) {
    const benchGroup = new THREE.Group();

    // Countertop (Heavy dark slate surface)
    const topGeo = new THREE.BoxGeometry(9.6, 0.18, 3.2);
    const topMat = new THREE.MeshStandardMaterial({
      color: 0x334155, // Slate
      roughness: 0.35,
      metalness: 0.25
    });
    const benchTop = new THREE.Mesh(topGeo, topMat);
    benchTop.position.set(0, 1.5, 0);
    benchTop.castShadow = true;
    benchTop.receiveShadow = true;
    benchGroup.add(benchTop);

    // Cabinetry / Frame Under Bench
    const frameGeo = new THREE.BoxGeometry(9.2, 1.35, 2.8);
    const frameMat = new THREE.MeshStandardMaterial({
      color: 0x94a3b8, // Light Steel Grey
      roughness: 0.45,
      metalness: 0.3
    });
    const frame = new THREE.Mesh(frameGeo, frameMat);
    frame.position.set(0, 0.7, 0);
    frame.castShadow = true;
    frame.receiveShadow = true;
    benchGroup.add(frame);

    // Overhead Hanging Luminaire Light Bar
    const lampGeo = new THREE.BoxGeometry(8.5, 0.12, 0.5);
    const lampMat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      emissive: 0xffffff,
      emissiveIntensity: 0.65
    });
    const lamp = new THREE.Mesh(lampGeo, lampMat);
    lamp.position.set(0, 6.2, 0);
    benchGroup.add(lamp);

    benchGroup.position.set(x, 0, z);
    scene.add(benchGroup);
  }

  function buildDecorativeFumeHood(x, z) {
    const hoodGroup = new THREE.Group();

    // Hood Cabinet Body
    const bodyGeo = new THREE.BoxGeometry(5.5, 5.0, 2.0);
    const bodyMat = new THREE.MeshStandardMaterial({
      color: 0x64748b,
      metalness: 0.5,
      roughness: 0.3
    });
    const body = new THREE.Mesh(bodyGeo, bodyMat);
    body.position.set(0, 2.5, 0);
    body.castShadow = true;
    hoodGroup.add(body);

    // Transparent Glass Sash Window
    const sashGeo = new THREE.BoxGeometry(5.1, 2.2, 0.05);
    const sashMat = new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.35,
      roughness: 0.1,
      metalness: 0.1
    });
    const sash = new THREE.Mesh(sashGeo, sashMat);
    sash.position.set(0, 2.3, 0.98);
    hoodGroup.add(sash);

    // Fume Duct Column (Exhaust)
    const ductGeo = new THREE.CylinderGeometry(0.35, 0.35, 2.8, 16);
    const ductMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.7, roughness: 0.2 });
    const duct = new THREE.Mesh(ductGeo, ductMat);
    duct.position.set(0, 5.8, 0);
    hoodGroup.add(duct);

    // Internal Worksurface
    const innerLight = new THREE.PointLight(0x38bdf8, 0.8, 4);
    innerLight.position.set(0, 3.2, 0.3);
    hoodGroup.add(innerLight);

    hoodGroup.position.set(x, 0, z);
    scene.add(hoodGroup);
  }

  // =========================================================================
  // Equipment Station Model Builders (8 Distinct Procedural Geometries)
  // =========================================================================

  function createStationLabelSprite(equipmentId, labelText) {
    const canvas = document.createElement("canvas");
    canvas.width = 512;
    canvas.height = 128;
    const ctx = canvas.getContext("2d");

    // Rounded background pill
    ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
    if (typeof ctx.roundRect === "function") {
      ctx.roundRect(8, 8, 496, 112, 20);
    } else {
      ctx.rect(8, 8, 496, 112);
    }
    ctx.fill();

    // Border stroke
    ctx.strokeStyle = "rgba(56, 189, 248, 0.65)";
    ctx.lineWidth = 4;
    ctx.stroke();

    // ID line (top)
    ctx.font = "bold 32px Inter, system-ui, sans-serif";
    ctx.fillStyle = "#38bdf8";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(equipmentId, 256, 44);

    // Name line (bottom)
    ctx.font = "600 24px Inter, system-ui, sans-serif";
    ctx.fillStyle = "#f8fafc";
    ctx.fillText(labelText || equipmentId, 256, 88);

    const texture = new THREE.CanvasTexture(canvas);
    texture.minFilter = THREE.LinearFilter;
    const spriteMat = new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false });
    const sprite = new THREE.Sprite(spriteMat);
    sprite.scale.set(2.4, 0.6, 1.0);
    return sprite;
  }

  function createStationModel(equipmentId, type) {
    const group = new THREE.Group();
    group.userData.equipmentId = equipmentId;
    group.userData.equipmentType = type;

    // 3D Station Billboard Label (matching exact DB catalog)
    const layout = EQUIPMENT_LAYOUT[equipmentId] || {};
    const labelSprite = createStationLabelSprite(equipmentId, layout.label || equipmentId);
    labelSprite.position.set(0, 2.65, 0);
    group.add(labelSprite);
    group.userData.labelSprite = labelSprite;

    // Status Base Glow Ring on floor/bench
    const ringGeo = new THREE.RingGeometry(0.7, 0.88, 32);
    const ringMat = new THREE.MeshBasicMaterial({
      color: STATUS_COLORS.IDLE,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.85
    });
    const statusRing = new THREE.Mesh(ringGeo, ringMat);
    statusRing.rotation.x = -Math.PI / 2;
    statusRing.position.y = 0.02;
    group.add(statusRing);
    group.userData.statusRing = statusRing;

    // Active Selection Marker Ring
    const selRingGeo = new THREE.RingGeometry(0.92, 1.05, 32);
    const selRingMat = new THREE.MeshBasicMaterial({
      color: 0x06b6d4, // Vibrant Cyan
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.0
    });
    const selectionRing = new THREE.Mesh(selRingGeo, selRingMat);
    selectionRing.rotation.x = -Math.PI / 2;
    selectionRing.position.y = 0.03;
    group.add(selectionRing);
    group.userData.selectionRing = selectionRing;

    // Emergency Flashing Beacon on Station Crown
    const beaconGeo = new THREE.CylinderGeometry(0.12, 0.16, 0.25, 16);
    const beaconMat = new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xef4444,
      emissiveIntensity: 0.0,
      transparent: true,
      opacity: 0.95
    });
    const beacon = new THREE.Mesh(beaconGeo, beaconMat);
    beacon.position.set(0, 2.2, 0);
    beacon.visible = false;
    group.add(beacon);
    group.userData.beacon = beacon;

    // Build specific equipment geometry based on equipment_type
    switch (type) {
      case "flow_reactor":
        buildFlowReactorGeometry(group);
        break;
      case "jacketed_reactor":
        buildJacketedReactorGeometry(group);
        break;
      case "microreactor":
        buildMicroreactorGeometry(group);
        break;
      case "glass_lined_stirred_tank":
        buildGlassLinedTankGeometry(group);
        break;
      case "photochemical_reactor":
        buildPhotochemicalReactorGeometry(group);
        break;
      case "continuous_stirred_tank":
        buildCSTRGeometry(group);
        break;
      case "packed_bed_column":
        buildPackedBedColumnGeometry(group);
        break;
      case "batch_crystallizer":
        buildBatchCrystallizerGeometry(group);
        break;
      default:
        buildJacketedReactorGeometry(group);
        break;
    }

    // Ensure every station (EQ-LAB-01..08) has a liquid core for pH/thermal color & bubbles
    if (!group.userData.liquid) {
      const fallbackLiquidMat = new THREE.MeshStandardMaterial({
        color: 0x38bdf8,
        transparent: true,
        opacity: 0.65,
        roughness: 0.1
      });
      const fallbackLiquid = new THREE.Mesh(
        new THREE.CylinderGeometry(0.36, 0.36, 0.62, 24),
        fallbackLiquidMat
      );
      fallbackLiquid.position.y = 0.62;
      group.add(fallbackLiquid);
      group.userData.liquid = fallbackLiquid;
    }

    return group;
  }

  // 1. Flow Reactor (Horizontal tubular reactor with coiled jacket & manifolds)
  function buildFlowReactorGeometry(group) {
    const steelMat = new THREE.MeshStandardMaterial({ color: 0xcfd8dc, metalness: 0.85, roughness: 0.2 });
    const copperMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.75, roughness: 0.3 });

    // Base Support Pedestal
    const base = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.15, 0.8), steelMat);
    base.position.y = 0.08;
    base.castShadow = true;
    group.add(base);

    // Horizontal Reactor Tube
    const tubeGeo = new THREE.CylinderGeometry(0.2, 0.2, 1.4, 24);
    const tube = new THREE.Mesh(tubeGeo, steelMat);
    tube.rotation.z = Math.PI / 2;
    tube.position.set(0, 0.6, 0);
    tube.castShadow = true;
    group.add(tube);

    // Spiral Coiled Heating Tube
    const coilGeo = new THREE.TorusGeometry(0.26, 0.03, 12, 32);
    for (let i = -4; i <= 4; i++) {
      const ring = new THREE.Mesh(coilGeo, copperMat);
      ring.rotation.y = Math.PI / 2;
      ring.position.set(i * 0.14, 0.6, 0);
      group.add(ring);
    }

    // Inlet and Outlet Vertical Pipes
    const inPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.5, 12), steelMat);
    inPipe.position.set(-0.65, 0.9, 0);
    group.add(inPipe);

    const outPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.5, 12), steelMat);
    outPipe.position.set(0.65, 0.9, 0);
    group.add(outPipe);

    // Digital Instrument Control Module
    const boxGeo = new THREE.BoxGeometry(0.4, 0.35, 0.25);
    const boxMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.4, roughness: 0.4 });
    const box = new THREE.Mesh(boxGeo, boxMat);
    box.position.set(0, 0.95, 0);
    group.add(box);

    const lcdGeo = new THREE.PlaneGeometry(0.25, 0.15);
    const lcdMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
    const lcd = new THREE.Mesh(lcdGeo, lcdMat);
    lcd.position.set(0, 0.95, 0.13);
    group.add(lcd);
  }

  // 2. Jacketed Reactor (Classic chemical reactor with outer transparent cooling jacket)
  function buildJacketedReactorGeometry(group) {
    const vesselMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.8, roughness: 0.2 });
    const jacketMat = new THREE.MeshStandardMaterial({
      color: 0x60a5fa,
      transparent: true,
      opacity: 0.45,
      roughness: 0.1,
      metalness: 0.2
    });

    // Vessel Body (Transparent Borosilicate Sight-Glass so liquid, impeller & bubbles are visible)
    const glassVesselMat = new THREE.MeshStandardMaterial({
      color: 0xe0f2fe,
      transparent: true,
      opacity: 0.24,
      roughness: 0.1,
      metalness: 0.05,
      depthWrite: false
    });
    const vessel = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.9, 32), glassVesselMat);
    vessel.position.y = 0.65;
    group.add(vessel);

    // Outer Jacket Sleeve
    const jacket = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.75, 32), jacketMat);
    jacket.position.y = 0.6;
    jacket.renderOrder = 2;
    group.add(jacket);

    // Bottom Hemispherical Base
    const hemi = new THREE.Mesh(new THREE.SphereGeometry(0.42, 32, 16, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), vesselMat);
    hemi.position.y = 0.2;
    group.add(hemi);

    // Top Flanged Lid
    const topCap = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.46, 0.08, 32), vesselMat);
    topCap.position.y = 1.14;
    group.add(topCap);

    // Agitator Motor on Top
    const motorMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.6, roughness: 0.3 });
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.2, 0.4, 20), motorMat);
    motor.position.y = 1.38;
    motor.castShadow = true;
    group.add(motor);

    // Agitator Shaft + Impeller (Animates when running)
    const agitatorGroup = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.75, 12), vesselMat);
    shaft.position.y = 0.65;
    agitatorGroup.add(shaft);

    const bladeGeo = new THREE.BoxGeometry(0.35, 0.06, 0.02);
    const blade1 = new THREE.Mesh(bladeGeo, vesselMat);
    blade1.position.y = 0.35;
    agitatorGroup.add(blade1);

    const blade2 = new THREE.Mesh(bladeGeo, vesselMat);
    blade2.rotation.y = Math.PI / 2;
    blade2.position.y = 0.35;
    agitatorGroup.add(blade2);

    group.add(agitatorGroup);
    group.userData.agitator = agitatorGroup;

    // Liquid Mesh
    const liquidMat = new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.6,
      roughness: 0.1
    });
    const liquid = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.4, 0.5, 24), liquidMat);
    liquid.position.y = 0.5;
    group.add(liquid);
    group.userData.liquid = liquid;
  }

  // 3. Microreactor (Precision CNC milled slab with microfluidic optical chips)
  function buildMicroreactorGeometry(group) {
    const metalMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.8, roughness: 0.2 });
    const glassMat = new THREE.MeshStandardMaterial({
      color: 0xbae6fd,
      transparent: true,
      opacity: 0.75,
      roughness: 0.05,
      metalness: 0.1
    });

    // CNC Base Block
    const base = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.25, 1.0), metalMat);
    base.position.y = 0.15;
    base.castShadow = true;
    group.add(base);

    // Microfluidic Glass Chip
    const chip = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.08, 0.7), glassMat);
    chip.position.y = 0.32;
    group.add(chip);

    // Fluidic Connectors (Capillary Tubing)
    const tubeMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.7, roughness: 0.2 });
    for (let i = -0.3; i <= 0.3; i += 0.2) {
      const fitting = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.18, 12), tubeMat);
      fitting.position.set(i, 0.45, -0.28);
      group.add(fitting);
    }

    // Instrumentation Display Tower
    const tower = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.6, 0.3), metalMat);
    tower.position.set(0.35, 0.55, 0.25);
    group.add(tower);

    const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.28, 0.2), new THREE.MeshBasicMaterial({ color: 0x10b981 }));
    screen.position.set(0.35, 0.65, 0.41);
    group.add(screen);
  }

  // 4. Glass-Lined Stirred Tank (Distinctive royal blue enamel glass lining)
  function buildGlassLinedTankGeometry(group) {
    const blueEnamelMat = new THREE.MeshStandardMaterial({
      color: 0x1e3a8a, // Deep Royal Blue Enamel Sight-Glass
      transparent: true,
      opacity: 0.36,
      depthWrite: false,
      roughness: 0.08,
      metalness: 0.25
    });
    const steelMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.8, roughness: 0.2 });

    // Vessel Body
    const vessel = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.48, 1.0, 32), blueEnamelMat);
    vessel.position.y = 0.7;
    vessel.castShadow = true;
    group.add(vessel);

    // Circular Sight Glass Window
    const sight = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.05, 16), steelMat);
    sight.rotation.x = Math.PI / 2;
    sight.position.set(0, 0.8, 0.48);
    group.add(sight);

    // Flanged Dome Top
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.48, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), blueEnamelMat);
    dome.position.y = 1.2;
    group.add(dome);

    // Top Drive Motor
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.38, 16), steelMat);
    motor.position.y = 1.55;
    group.add(motor);

    // Internal Agitator
    const agitator = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.8, 12), steelMat);
    shaft.position.y = 0.7;
    agitator.add(shaft);

    const blade = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.05, 0.04), steelMat);
    blade.position.y = 0.4;
    agitator.add(blade);
    group.add(agitator);
    group.userData.agitator = agitator;
  }

  // 5. Photochemical Reactor (Reaction well with glowing vertical UV photochemical lamp)
  function buildPhotochemicalReactorGeometry(group) {
    const steelMat = new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.75, roughness: 0.25 });
    const glassMat = new THREE.MeshStandardMaterial({
      color: 0xc084fc,
      transparent: true,
      opacity: 0.5,
      roughness: 0.1
    });

    // Outer Immersion Well Vessel
    const vessel = new THREE.Mesh(new THREE.CylinderGeometry(0.44, 0.44, 1.0, 32), glassMat);
    vessel.position.y = 0.7;
    group.add(vessel);

    // Central Photochemical UV Lamp Tube (Vibrant Emissive Violet)
    const lampMat = new THREE.MeshStandardMaterial({
      color: 0xc084fc,
      emissive: 0x8b5cf6,
      emissiveIntensity: 1.2,
      roughness: 0.1
    });
    const uvLamp = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.95, 20), lampMat);
    uvLamp.position.y = 0.7;
    group.add(uvLamp);

    // Local UV Glow PointLight
    const uvLight = new THREE.PointLight(0x8b5cf6, 1.2, 3.5);
    uvLight.position.set(0, 0.8, 0);
    group.add(uvLight);

    // Top & Bottom Stainless Flanges
    const bottomCap = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.1, 32), steelMat);
    bottomCap.position.y = 0.15;
    group.add(bottomCap);

    const topCap = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.12, 32), steelMat);
    topCap.position.y = 1.25;
    group.add(topCap);
  }

  // 6. Continuous Stirred Tank Reactor (CSTR with continuous feed and overflow pipes)
  function buildCSTRGeometry(group) {
    const steelMat = new THREE.MeshStandardMaterial({ color: 0xd1d5db, metalness: 0.85, roughness: 0.15 });

    // Tank Body (Semi-transparent sight-glass so inner reaction is visible)
    const cstrGlassMat = new THREE.MeshStandardMaterial({
      color: 0xd1d5db,
      transparent: true,
      opacity: 0.32,
      depthWrite: false,
      metalness: 0.4,
      roughness: 0.15
    });
    const vessel = new THREE.Mesh(new THREE.CylinderGeometry(0.44, 0.44, 0.95, 32), cstrGlassMat);
    vessel.position.y = 0.65;
    group.add(vessel);

    // Continuous Overhead Feed Inlet Pipe
    const inPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.45, 12), steelMat);
    inPipe.position.set(-0.25, 1.3, 0);
    group.add(inPipe);

    // Continuous Side Overflow Discharge Pipe
    const outPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.35, 12), steelMat);
    outPipe.rotation.z = Math.PI / 2;
    outPipe.position.set(0.55, 0.8, 0);
    group.add(outPipe);

    // Top Impeller Motor
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.35, 20), steelMat);
    motor.position.y = 1.35;
    group.add(motor);

    // Agitator Impeller
    const agitator = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.75, 12), steelMat);
    shaft.position.y = 0.65;
    agitator.add(shaft);

    const turbine = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.05, 0.03), steelMat);
    turbine.position.y = 0.35;
    agitator.add(turbine);
    group.add(agitator);
    group.userData.agitator = agitator;
  }

  // 7. Packed Bed Column (Tall vertical distillation/adsorption column with packing)
  function buildPackedBedColumnGeometry(group) {
    const steelMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.8, roughness: 0.2 });
    const glassMat = new THREE.MeshStandardMaterial({
      color: 0xbae6fd,
      transparent: true,
      opacity: 0.45,
      roughness: 0.15
    });

    // Tall Column Cylinder (Height 5.2 units)
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 4.6, 32), glassMat);
    col.position.y = 2.8;
    col.castShadow = true;
    group.add(col);

    // Packing Saddles / Beads Visual Rings inside column
    const packMat = new THREE.MeshStandardMaterial({ color: 0xfde047, roughness: 0.6, metalness: 0.1 });
    for (let y = 1.2; y <= 4.2; y += 0.4) {
      const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.2, 16), packMat);
      ring.position.y = y;
      group.add(ring);
    }

    // Top Liquid Distributor Head
    const topCap = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.35, 24), steelMat);
    topCap.position.y = 5.25;
    group.add(topCap);

    // Bottom Collector Cone
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.45, 0.6, 24), steelMat);
    cone.rotation.x = Math.PI;
    cone.position.y = 0.65;
    group.add(cone);

    // 4 Structural Tripod Support Legs
    for (let a = 0; a < Math.PI * 2; a += Math.PI / 2) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.9, 12), steelMat);
      leg.position.set(Math.cos(a) * 0.45, 0.45, Math.sin(a) * 0.45);
      leg.castShadow = true;
      group.add(leg);
    }
  }

  // 8. Batch Crystallizer (Large crystallization tank with external cooling coils)
  function buildBatchCrystallizerGeometry(group) {
    const vesselMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.7, roughness: 0.25 });
    const coilMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, metalness: 0.6, roughness: 0.3 });

    // Upper Cylindrical Body (Semi-transparent sight-glass)
    const bodyMat = new THREE.MeshStandardMaterial({
      color: 0x64748b,
      transparent: true,
      opacity: 0.32,
      depthWrite: false,
      metalness: 0.4,
      roughness: 0.2
    });
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 0.7, 1.4, 32), bodyMat);
    body.position.y = 1.6;
    group.add(body);

    // Lower Inverted Conical Bottom
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.7, 0.75, 32), vesselMat);
    cone.rotation.x = Math.PI;
    cone.position.y = 0.55;
    cone.castShadow = true;
    group.add(cone);

    // External Cooling Helical Coil Rings
    for (let y = 1.0; y <= 2.1; y += 0.25) {
      const coil = new THREE.Mesh(new THREE.TorusGeometry(0.76, 0.04, 12, 32), coilMat);
      coil.rotation.x = Math.PI / 2;
      coil.position.y = y;
      group.add(coil);
    }

    // Heavy Top Agitator Drive
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.45, 20), vesselMat);
    motor.position.y = 2.5;
    group.add(motor);

    // Internal Draft-Tube Impeller
    const agitator = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1.4, 12), vesselMat);
    shaft.position.y = 1.4;
    agitator.add(shaft);

    const blade = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.08, 0.04), vesselMat);
    blade.position.y = 0.9;
    agitator.add(blade);
    group.add(agitator);
    group.userData.agitator = agitator;

    // 4 Heavy Tubular Steel Support Legs
    for (let a = 0; a < Math.PI * 2; a += Math.PI / 2) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1.0, 12), vesselMat);
      leg.position.set(Math.cos(a) * 0.72, 0.5, Math.sin(a) * 0.72);
      leg.castShadow = true;
      group.add(leg);
    }
  }

  // =========================================================================
  // Telemetry Sync & State Update
  // =========================================================================

  function updateEquipment(equipmentList) {
    if (!scene || !Array.isArray(equipmentList)) return;

    equipmentList.forEach((eq) => {
      const id = eq.equipment_id;
      let stationGroup = stations[id];

      // If station doesn't exist yet, instantiate it!
      if (!stationGroup) {
        const layout = EQUIPMENT_LAYOUT[id] || { x: 0, y: 1.6, z: 0 };
        const eqType = eq.equipment_type || eq.type || "jacketed_reactor";
        stationGroup = createStationModel(id, eqType);
        stationGroup.position.set(layout.x, layout.y, layout.z);
        scene.add(stationGroup);
        stations[id] = stationGroup;
      }

      // Store latest live backend attributes on group
      stationGroup.userData.raw = eq;
      stationGroup.userData.status = eq.status || "IDLE";
      stationGroup.userData.isRunning = eq.status === "RUNNING";
      const hasActiveFault = eq.active_fault && eq.active_fault !== "NONE" && eq.active_fault !== "null" && eq.active_fault !== "";
      const hasConditionFault = eq.condition_label && eq.condition_label.includes("FAULT");
      stationGroup.userData.hasFault = Boolean(hasActiveFault || hasConditionFault);

      // 1. Update Base Status Ring Color
      const ring = stationGroup.userData.statusRing;
      if (ring) {
        let colorHex = STATUS_COLORS.IDLE;
        if (stationGroup.userData.hasFault) {
          colorHex = STATUS_COLORS.CRITICAL;
        } else if (eq.status === "RUNNING") {
          colorHex = STATUS_COLORS.RUNNING;
        } else if (eq.maintenance_due) {
          colorHex = STATUS_COLORS.MAINTENANCE_DUE;
        }
        ring.material.color.setHex(colorHex);
      }

      // 2. Emergency Beacon for Critical Fault
      const beacon = stationGroup.userData.beacon;
      if (beacon) {
        beacon.visible = stationGroup.userData.hasFault;
      }

      // 3. Live Liquid Color (pH + Thermal State) & Gas Bubble Intensity
      const tel = eq.telemetry || {};
      const tempVal = Number(tel.temperature ?? 25.0);
      const phVal = tel.pH != null ? Number(tel.pH) : null;
      const gasVal = Number(tel.gas ?? 15.0);
      stationGroup.userData.gasLevel = gasVal;
      stationGroup.userData.ventOpen = Boolean(eq.scada && eq.scada.vent_valve_open);

      // Lazily create 3D vent steam particles above station
      if (!stationGroup.userData.ventSteam) {
        const steam = [];
        const sGeo = new THREE.SphereGeometry(0.065, 8, 8);
        const sMat = new THREE.MeshBasicMaterial({ color: 0xe2e8f0, transparent: true, opacity: 0.55 });
        for (let i = 0; i < 6; i++) {
          const s = new THREE.Mesh(sGeo, sMat);
          s.position.set(0.22 + (i % 2) * 0.05, 1.55 + i * 0.14, 0);
          s.visible = false;
          stationGroup.add(s);
          steam.push(s);
        }
        stationGroup.userData.ventSteam = steam;
      }

      const liquid = stationGroup.userData.liquid;
      if (liquid && liquid.material) {
        let liqColor = 0x38bdf8; // Neutral Cyan-Blue
        if (tempVal >= 70.0) {
          liqColor = 0xef4444; // Hot / Thermal Alert Red
        } else if (phVal !== null) {
          if (phVal < 5.5) liqColor = 0xf97316;      // Acidic Orange
          else if (phVal > 8.5) liqColor = 0xa855f7; // Basic Violet
          else liqColor = 0x06b6d4;                  // Neutral Teal-Cyan
        }
        liquid.material.color.setHex(liqColor);
        if (liquid.material.emissive) {
          liquid.material.emissive.setHex(stationGroup.userData.isRunning ? liqColor : 0x000000);
          liquid.material.emissiveIntensity = tempVal >= 70.0 ? 0.45 : (stationGroup.userData.isRunning ? 0.18 : 0.0);
        }

        // Lazily create rising 3D gas bubbles inside the liquid vessel
        if (!stationGroup.userData.bubbles) {
          const bubbles = [];
          const bGeo = new THREE.SphereGeometry(0.032, 8, 8);
          const bMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.78 });
          for (let i = 0; i < 10; i++) {
            const b = new THREE.Mesh(bGeo, bMat);
            const angle = (i / 10) * Math.PI * 2;
            const rad = 0.08 + (i % 3) * 0.08;
            b.position.set(Math.cos(angle) * rad, 0.32 + (i % 4) * 0.1, Math.sin(angle) * rad);
            b.userData.offset = i * 0.37;
            b.visible = false;
            stationGroup.add(b);
            bubbles.push(b);
          }
          stationGroup.userData.bubbles = bubbles;
        }
      }
    });

    // Refresh selection highlight
    updateSelectionHighlight();
  }

  function selectEquipment(equipmentId) {
    if (!equipmentId) return;
    selectedEquipmentId = equipmentId;
    updateSelectionHighlight();

    // Disable auto-rotate while station is selected
    if (controls) {
      controls.autoRotate = false;
    }
    if (idleTimer) {
      clearTimeout(idleTimer);
      idleTimer = null;
    }

    // Smoothly pan camera target toward the selected equipment
    const stationGroup = stations[equipmentId];
    if (stationGroup) {
      const pos = stationGroup.position;
      targetControlsLookAt = new THREE.Vector3(pos.x, pos.y + 0.6, pos.z);
      targetCameraPos = new THREE.Vector3(pos.x, pos.y + 4.5, pos.z + 7.5);
    }
  }

  function updateSelectionHighlight() {
    Object.keys(stations).forEach((id) => {
      const group = stations[id];
      const selRing = group.userData.selectionRing;
      if (selRing) {
        selRing.material.opacity = id === selectedEquipmentId ? 0.95 : 0.0;
      }
    });
  }

  // =========================================================================
  // User Interaction & Raycasting
  // =========================================================================

  function setupEvents() {
    if (!renderer || !renderer.domElement) return;
    const dom = renderer.domElement;

    dom.addEventListener("pointerdown", (e) => {
      isDragging = false;
      pointerDownPos = { x: e.clientX, y: e.clientY };
    });

    dom.addEventListener("pointermove", (e) => {
      const dx = Math.abs(e.clientX - pointerDownPos.x);
      const dy = Math.abs(e.clientY - pointerDownPos.y);
      if (dx > 4 || dy > 4) {
        isDragging = true;
      }
    });

    dom.addEventListener("pointerup", (e) => {
      if (isDragging) return; // Ignore drag/orbit gestures

      const rect = dom.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const intersects = raycaster.intersectObjects(scene.children, true);

      for (let hit of intersects) {
        let curr = hit.object;
        while (curr && curr !== scene) {
          if (curr.userData && curr.userData.equipmentId) {
            const hitId = curr.userData.equipmentId;
            selectEquipment(hitId);
            if (typeof onSelectCallback === "function") {
              onSelectCallback(hitId, curr.userData.raw);
            }
            return;
          }
          curr = curr.parent;
        }
      }
    });

    // Resize event
    window.addEventListener("resize", onResize);

    // Tab visibility handling (pause animation loop when tab is hidden)
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        pause();
      } else {
        resume();
      }
    });
  }

  function onResize() {
    if (!container || !camera || !renderer) return;
    const width = container.clientWidth || 800;
    const height = container.clientHeight || 560;

    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
  }

  function pause() {
    isRunning = false;
    if (animId) {
      cancelAnimationFrame(animId);
      animId = null;
    }
  }

  function resume() {
    if (!isRunning) {
      isRunning = true;
      animate();
    }
  }

  // =========================================================================
  // Render & Animation Loop
  // =========================================================================

  function animate() {
    if (!isRunning) return;
    animId = requestAnimationFrame(animate);

    const time = performance.now() * 0.003;

    // 1. Controls update (Damping & Auto-rotate)
    if (controls) {
      controls.update();
    }

    // 2. Camera Smooth Lerp when focusing on selected equipment
    if (targetControlsLookAt && controls) {
      controls.target.lerp(targetControlsLookAt, 0.06);
      if (controls.target.distanceTo(targetControlsLookAt) < 0.05) {
        targetControlsLookAt = null;
      }
    }
    if (targetCameraPos && camera) {
      camera.position.lerp(targetCameraPos, 0.05);
      if (camera.position.distanceTo(targetCameraPos) < 0.08) {
        targetCameraPos = null;
      }
    }

    // 3. Equipment animations
    Object.values(stations).forEach((group) => {
      // Rotate agitators when station is RUNNING
      if (group.userData.isRunning && group.userData.agitator) {
        group.userData.agitator.rotation.y += 0.09;
      }

      // Gentle oscillation on liquid level
      if (group.userData.isRunning && group.userData.liquid) {
        group.userData.liquid.scale.y = 1.0 + Math.sin(time * 3) * 0.02;
      }

      // Rising 3D gas bubbles when reaction is running
      if (group.userData.bubbles) {
        const showBubbles = Boolean(group.userData.isRunning);
        const speed = 0.006 + Math.min(0.025, ((group.userData.gasLevel || 15) / 300) * 0.02);
        group.userData.bubbles.forEach((b) => {
          b.visible = showBubbles;
          if (showBubbles) {
            b.position.y += speed;
            if (b.position.y > 0.78) b.position.y = 0.30;
          }
        });
      }

      // Rising 3D vent steam when SCADA Vent Valve is OPEN
      if (group.userData.ventSteam) {
        const showSteam = Boolean(group.userData.ventOpen && group.userData.isRunning);
        group.userData.ventSteam.forEach((s) => {
          s.visible = showSteam;
          if (showSteam) {
            s.position.y += 0.016;
            if (s.position.y > 2.65) s.position.y = 1.55;
          }
        });
      }

      // Flashing Emergency Beacon when station has an active fault
      if (group.userData.hasFault && group.userData.beacon) {
        const pulse = 0.5 + 0.5 * Math.sin(time * 8);
        group.userData.beacon.material.emissiveIntensity = pulse * 1.5;
        group.userData.beacon.rotation.y += 0.08;
      }

      // Subtle pulse on selection ring
      const selRing = group.userData.selectionRing;
      if (selRing && selRing.material.opacity > 0.1) {
        selRing.scale.setScalar(1.0 + Math.sin(time * 4) * 0.03);
      }
    });

    renderer.render(scene, camera);
  }

  function getSelectedEquipmentId() {
    return selectedEquipmentId;
  }

  function getAutoRotateState() {
    return controls ? controls.autoRotate : false;
  }

  function getBeaconStates() {
    const res = {};
    Object.entries(stations).forEach(([id, g]) => {
      res[id] = !!(g.userData.beacon && g.userData.beacon.visible);
    });
    return res;
  }

  return {
    init,
    updateEquipment,
    selectEquipment,
    getSelectedEquipmentId,
    getAutoRotateState,
    getBeaconStates,
    onResize,
    pause,
    resume
  };
})();

window.Twin3D = Twin3D;
