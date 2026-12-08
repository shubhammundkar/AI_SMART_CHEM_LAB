/**
 * SmartChem Lab - Interactive 3D Glass Reactor & Chemical Dosing Visualizer
 * Dark industrial control-room Three.js scene showing:
 * - Borosilicate glass reactor vessel with spinning impeller
 * - Heating/cooling jacket coil (glows icy blue or hot amber)
 * - Overhead reagent dosing flasks with animated pouring liquid stream
 * - Rising liquid level, smooth pH/conversion color reaction, gas bubbles & vent vapor
 */
window.Reactor3D = (function () {
  let scene, camera, renderer, controls, container;
  let liquidMesh, liquidMat, impellerGroup, coilMat, pourStreamMesh, pourStreamMat;
  let bubbles = [];
  let ventVapors = [];
  let animId = null;

  let state = {
    active: false,
    tempC: 25,
    pH: 7.0,
    conversionPct: 0,
    gasPpm: 15,
    agitatorRpm: 350,
    coolingPct: 20,
    heatingPct: 0,
    ventOpen: false,
    interlockTripped: false,
    pouringTimer: 0,
    pourColor: 0x38bdf8,
    targetLiquidColor: new THREE.Color(0x06b6d4),
  };

  function init(containerId) {
    container = document.getElementById(containerId);
    if (!container || typeof THREE === "undefined") return;
    if (renderer) {
      onResize();
      return;
    }

    const w = container.clientWidth || 520;
    const h = container.clientHeight || 320;

    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b1120);
    scene.fog = new THREE.FogExp2(0x0b1120, 0.045);

    camera = new THREE.PerspectiveCamera(42, w / h, 0.1, 50);
    camera.position.set(3.4, 2.7, 4.2);

    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    if (THREE.OrbitControls) {
      controls = new THREE.OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.target.set(0, 1.15, 0);
      controls.minDistance = 2.4;
      controls.maxDistance = 8.0;
    }

    // Lighting
    scene.add(new THREE.AmbientLight(0x94a3b8, 0.9));
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.3);
    keyLight.position.set(4, 7, 5);
    scene.add(keyLight);
    const rimLight = new THREE.PointLight(0x38bdf8, 1.4, 12);
    rimLight.position.set(-3, 3, -2);
    scene.add(rimLight);

    // Dark industrial grid floor
    const grid = new THREE.GridHelper(12, 24, 0x1e293b, 0x1e293b);
    scene.add(grid);

    buildReactor();
    window.addEventListener("resize", onResize);
    animate();
  }

  function buildReactor() {
    const steelMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.85, roughness: 0.22 });
    const darkMetalMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.7, roughness: 0.35 });

    // Base stand
    const base = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, 0.16, 32), darkMetalMat);
    base.position.y = 0.08;
    scene.add(base);

    // Glass vessel shell
    const glassMat = new THREE.MeshPhysicalMaterial({
      color: 0xe0f2fe,
      transparent: true,
      opacity: 0.22,
      roughness: 0.08,
      metalness: 0.05,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    const vessel = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 0.85, 1.75, 36, 1, true), glassMat);
    vessel.position.y = 1.05;
    scene.add(vessel);

    // Top & bottom flanges
    const bottomCap = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 0.9, 0.1, 32), steelMat);
    bottomCap.position.y = 0.21;
    scene.add(bottomCap);

    const topCap = new THREE.Mesh(new THREE.CylinderGeometry(0.92, 0.92, 0.12, 32), steelMat);
    topCap.position.y = 1.96;
    scene.add(topCap);

    // Agitator motor on top
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.38, 20), darkMetalMat);
    motor.position.y = 2.21;
    scene.add(motor);

    // Heating/cooling jacket torus coils around vessel
    coilMat = new THREE.MeshStandardMaterial({
      color: 0x64748b,
      emissive: 0x000000,
      metalness: 0.75,
      roughness: 0.25,
    });
    for (let i = 0; i < 4; i++) {
      const coil = new THREE.Mesh(new THREE.TorusGeometry(0.9, 0.035, 12, 36), coilMat);
      coil.rotation.x = Math.PI / 2;
      coil.position.y = 0.52 + i * 0.32;
      scene.add(coil);
    }

    // Liquid inside reactor
    liquidMat = new THREE.MeshStandardMaterial({
      color: 0x06b6d4,
      emissive: 0x06b6d4,
      emissiveIntensity: 0.18,
      transparent: true,
      opacity: 0.78,
      roughness: 0.15,
    });
    liquidMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.79, 0.79, 1.0, 32), liquidMat);
    liquidMesh.position.y = 0.76;
    scene.add(liquidMesh);

    // Spinning impeller shaft + blades
    impellerGroup = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 1.7, 12), steelMat);
    shaft.position.y = 1.15;
    impellerGroup.add(shaft);
    for (let a = 0; a < 2; a++) {
      const blade = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.11, 0.03), steelMat);
      blade.position.y = 0.45;
      blade.rotation.y = a * (Math.PI / 2);
      impellerGroup.add(blade);
    }
    scene.add(impellerGroup);

    // Overhead Reagent Dosing Flask (left) + Feed Pipe
    const flaskGlass = new THREE.Mesh(
      new THREE.CylinderGeometry(0.28, 0.34, 0.65, 24),
      new THREE.MeshStandardMaterial({ color: 0xf97316, transparent: true, opacity: 0.65, roughness: 0.15 })
    );
    flaskGlass.position.set(-1.35, 2.35, 0);
    scene.add(flaskGlass);

    const pipeH = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 1.15, 12), steelMat);
    pipeH.rotation.z = Math.PI / 2;
    pipeH.position.set(-0.78, 2.02, 0);
    scene.add(pipeH);

    // Animated pouring liquid stream inside reactor
    pourStreamMat = new THREE.MeshBasicMaterial({ color: 0xf97316, transparent: true, opacity: 0.85 });
    pourStreamMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.048, 1.25, 12), pourStreamMat);
    pourStreamMesh.position.set(-0.22, 1.35, 0);
    pourStreamMesh.visible = false;
    scene.add(pourStreamMesh);

    // Vent pipe on right
    const ventPipe = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.65, 12), steelMat);
    ventPipe.position.set(0.45, 2.3, 0);
    scene.add(ventPipe);

    // Gas bubbles inside liquid
    const bGeo = new THREE.SphereGeometry(0.036, 8, 8);
    const bMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.8 });
    for (let i = 0; i < 18; i++) {
      const b = new THREE.Mesh(bGeo, bMat);
      const ang = (i / 18) * Math.PI * 2;
      const r = 0.15 + (i % 4) * 0.14;
      b.position.set(Math.cos(ang) * r, 0.3 + (i % 5) * 0.18, Math.sin(ang) * r);
      b.visible = false;
      scene.add(b);
      bubbles.push(b);
    }

    // Vent steam particles above vent pipe
    const vGeo = new THREE.SphereGeometry(0.075, 8, 8);
    const vMat = new THREE.MeshBasicMaterial({ color: 0xcbd5e1, transparent: true, opacity: 0.45 });
    for (let i = 0; i < 8; i++) {
      const v = new THREE.Mesh(vGeo, vMat);
      v.position.set(0.45 + (Math.random() - 0.5) * 0.1, 2.65 + i * 0.14, (Math.random() - 0.5) * 0.1);
      v.visible = false;
      scene.add(v);
      ventVapors.push(v);
    }
  }

  function triggerPour(colorHex = 0xf97316, durationFrames = 90) {
    state.pouringTimer = durationFrames;
    state.pourColor = colorHex;
    if (pourStreamMat) pourStreamMat.color.setHex(colorHex);
  }

  function updateFromScada(st) {
    if (!st) return;
    const wasActive = state.active;
    state.active = Boolean(st.active);
    state.tempC = Number(st.live_temp_C ?? 25);
    state.pH = st.live_pH != null ? Number(st.live_pH) : null;
    state.conversionPct = Number(st.conversion_pct ?? 0);
    state.gasPpm = Number(st.live_gas_ppm ?? 15);
    state.agitatorRpm = Number(st.agitator_rpm ?? 0);
    state.coolingPct = Number(st.cooling_valve_pct ?? 0);
    state.heatingPct = Number(st.heating_power_pct ?? 0);
    state.ventOpen = Boolean(st.vent_valve_open);
    state.interlockTripped = Boolean(st.interlock_tripped);

    // Trigger automatic chemical pour when a reaction newly starts
    if (!wasActive && state.active) {
      triggerPour(state.pH !== null && state.pH < 6 ? 0xf97316 : 0x38bdf8, 110);
    }

    // Determine target liquid color from pH + temperature + conversion
    let hex = 0x06b6d4;
    if (state.tempC >= 70) {
      hex = 0xef4444; // Hot / thermal spike red
    } else if (state.pH !== null) {
      if (state.pH < 5.5) hex = 0xf97316;       // Acidic orange
      else if (state.pH > 8.5) hex = 0xa855f7;  // Basic purple
      else hex = 0x10b981;                      // Neutralized emerald-teal
    }
    state.targetLiquidColor.setHex(hex);
  }

  function animate() {
    animId = requestAnimationFrame(animate);
    if (!renderer || !scene || !camera) return;

    // 1. Spin impeller proportional to agitator RPM
    if (impellerGroup && state.active) {
      impellerGroup.rotation.y += 0.02 + (state.agitatorRpm / 1000) * 0.18;
    }

    // 2. Smooth liquid color & rising level with conversion/pouring
    if (liquidMesh && liquidMat) {
      liquidMat.color.lerp(state.targetLiquidColor, 0.05);
      liquidMat.emissive.lerp(state.targetLiquidColor, 0.05);
      liquidMat.emissiveIntensity = state.tempC >= 70 ? 0.55 : (state.active ? 0.22 : 0.08);
      const targetScaleY = state.active ? (0.65 + (state.conversionPct / 100) * 0.45) : 0.45;
      liquidMesh.scale.y += (targetScaleY - liquidMesh.scale.y) * 0.06;
      liquidMesh.position.y = 0.26 + (liquidMesh.scale.y * 0.5);
    }

    // 3. Jacket coil glow (blue cooling vs orange heating)
    if (coilMat) {
      if (state.coolingPct > 55) {
        coilMat.emissive.setHex(0x0ea5e9);
        coilMat.emissiveIntensity = (state.coolingPct / 100) * 0.7;
      } else if (state.heatingPct > 25) {
        coilMat.emissive.setHex(0xf97316);
        coilMat.emissiveIntensity = (state.heatingPct / 100) * 0.85;
      } else {
        coilMat.emissiveIntensity = 0.05;
      }
    }

    // 4. Chemical pouring stream animation
    if (pourStreamMesh) {
      if (state.pouringTimer > 0) {
        state.pouringTimer--;
        pourStreamMesh.visible = true;
        pourStreamMesh.scale.x = 0.85 + Math.sin(state.pouringTimer * 0.4) * 0.18;
      } else {
        pourStreamMesh.visible = false;
      }
    }

    // 5. Rising gas bubbles
    const bSpeed = 0.008 + Math.min(0.03, (state.gasPpm / 300) * 0.025);
    const maxBubbleY = liquidMesh ? 0.26 + liquidMesh.scale.y : 1.1;
    bubbles.forEach((b) => {
      b.visible = state.active;
      if (state.active) {
        b.position.y += bSpeed;
        if (b.position.y > maxBubbleY) b.position.y = 0.30;
      }
    });

    // 6. Vent vapor steam when vent valve is open
    ventVapors.forEach((v) => {
      v.visible = state.ventOpen && state.active;
      if (v.visible) {
        v.position.y += 0.018;
        if (v.position.y > 3.6) v.position.y = 2.62;
      }
    });

    if (controls) controls.update();
    renderer.render(scene, camera);
  }

  function onResize() {
    if (!container || !renderer || !camera) return;
    const w = container.clientWidth || 520;
    const h = container.clientHeight || 320;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }

  return { init, updateFromScada, triggerPour, onResize };
})();
