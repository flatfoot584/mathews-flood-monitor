    const escapeHTML = value => String(value ?? 'Unknown').replace(/[&<>"']/g, ch => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[ch]));
    const floodData = JSON.parse(document.getElementById('flood-data').textContent);
    const curr = floodData.status.current_conditions || {};
    const fort = floodData.status.fort_monroe || {};
    const outl = floodData.status.forecast_48h_outlook || {};
    const fcst = floodData.forecast || [];

    // 1. LEAFLET INTERACTIVE MAP — Centered on Daniel Ave Benchmark (37.420183, -76.406550)
    const map = L.map('flood-map', {
      center: [37.420183, -76.406550],
      zoom: 14,
      scrollWheelZoom: false
    });

    // Base tile layers (100% free, zero API key required, zero watermarks)
    const osmLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a> contributors'
    }).addTo(map);

    const esriImagery = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics, USDA FSA, USGS, Aerogrid, IGN, IGP, and the GIS User Community'
    });

    const esriTopo = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri &mdash; USGS, NOAA'
    });

    const esriOcean = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 13,
      attribution: 'Tiles &copy; Esri &mdash; NOAA, GEBCO'
    });

    // Add basemap layer control
    L.control.layers({
      "OpenStreetMap (Streets & Water)": osmLayer,
      "High-Res Satellite (Esri Imagery)": esriImagery,
      "Esri Topographic": esriTopo,
      "Esri Marine / Ocean": esriOcean
    }, null, { position: 'topright' }).addTo(map);

    // Sensor Station Markers
    const wrvv2Marker = L.circleMarker([37.4082, -76.4714], {
      radius: 9,
      fillColor: curr.ware_river_stage_mllw_ft >= 4.0 ? '#ea580c' : '#10b981',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.9
    }).addTo(map);
    wrvv2Marker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Ware River near Schley (WRVV2)</div>
        <div class="text-xs text-slate-600">Primary Local Reference Gauge</div>
        <div class="text-base font-extrabold text-sky-900 font-mono">${curr.ware_river_stage_mllw_ft || 'N/A'} ft MLLW</div>
        <div class="text-[11px] text-slate-500">Flood Action Threshold: 3.99 ft</div>
      </div>
    `);

    const yorktownMarker = L.circleMarker([37.2267, -76.4789], {
      radius: 8,
      fillColor: '#0284c7',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }).addTo(map);
    yorktownMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Yorktown USCG Station (8637689)</div>
        <div class="text-xs text-slate-600">Primary Meteorological Reference</div>
        <div class="text-sm font-bold text-slate-900 font-mono">${curr.yorktown_wind_speed_mph || 'N/A'} mph from ${escapeHTML(curr.yorktown_wind_dir_cardinal || 'N/A')}</div>
        <div class="text-[11px] text-slate-500">Baro: ${curr.yorktown_baro_pressure_mb || 'N/A'} mb</div>
      </div>
    `);

    const windmillMarker = L.circleMarker([37.6150, -76.2900], {
      radius: 8,
      fillColor: '#0d9488',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }).addTo(map);
    windmillMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Windmill Point (8636580)</div>
        <div class="text-xs text-slate-600">Northern Bay Storm Surge Reference</div>
        <div class="text-sm font-bold text-slate-900 font-mono">+${curr.windmill_point_storm_surge_residual_ft ?? 'Unknown'} ft Surge Residual</div>
      </div>
    `);

    const sewellsMarker = L.circleMarker([36.9467, -76.3300], {
      radius: 8,
      fillColor: '#2563eb',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }).addTo(map);
    sewellsMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Sewells Point / Norfolk (8638610)</div>
        <div class="text-xs text-slate-600">Southern Bay Storm Surge Reference</div>
        <div class="text-sm font-bold text-slate-900 font-mono">+${curr.sewells_point_storm_surge_residual_ft ?? 'Unknown'} ft Surge Residual</div>
        <div class="text-[11px] text-slate-500">Paired with Windmill Pt across 46.2 mi for hydraulic slope</div>
      </div>
    `);

    const fortMarker = L.circleMarker([37.0042, -76.3006], {
      radius: 8,
      fillColor: '#8b5cf6',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }).addTo(map);
    fortMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Fort Monroe (FTMV2 / USGS 0204289994)</div>
        <div class="text-xs text-purple-700 font-semibold">Candidate Evaluation Sensor</div>
        <div class="text-sm font-bold text-slate-900 font-mono">${fort.elevation_navd88_ft ?? 'N/A'} ft NAVD88 (${fort.water_level_mllw_ft ?? 'N/A'} ft MLLW)</div>
        <div class="text-[11px] text-slate-500">Live measurements archived for prospective model validation.</div>
      </div>
    `);

    // Primary Ground-Truth Benchmark Marker (Daniel Ave & Blackwater Creek)
    const benchmarkMarker = L.circleMarker([37.420183, -76.406550], {
      radius: 11,
      fillColor: '#f59e0b',
      color: '#ffffff',
      weight: 3,
      opacity: 1,
      fillOpacity: 0.95
    }).addTo(map);

    benchmarkMarker.bindPopup(`
      <div class="p-1.5 space-y-1.5 min-w-[220px]">
        <div class="font-bold text-sm text-slate-900 flex items-center gap-1.5">
          <span class="text-amber-500 font-bold">&#9733;</span> Primary Observation Benchmark
        </div>
        <div class="text-xs text-slate-600 font-medium">Daniel Ave &bull; Blackwater, Mathews County</div>
        <div class="text-[11px] font-mono text-slate-500">Coords: 37.420183, -76.406550</div>
        <div class="text-xs font-mono text-slate-700 bg-slate-100 p-1 rounded">LiDAR Elevation: 2.76' NAVD88 (4.40' MLLW)</div>
        <div class="pt-1 border-t border-slate-100 flex items-baseline justify-between">
          <span class="text-xs text-slate-500">Current Depth:</span>
          <span class="text-base font-black text-sky-900 font-mono">${curr.estimated_local_flood_depth_in ?? 'Unknown'}"</span>
        </div>
        <div class="text-[11px] font-semibold ${curr.estimated_local_flood_depth_in > 0 ? 'text-amber-600' : 'text-emerald-600'}">
          Passability: ${escapeHTML(curr.vehicle_passability || 'Unknown')}
        </div>
      </div>
    `);

    // 1. Mobjack Bay Estates & Blackwater Community Monitored Perimeter (Yellow Boundary)
    const communityPerimeterCoords = [
      [37.4223, -76.4116], [37.4223, -76.4095], [37.4222, -76.4070],
      [37.422202, -76.407005], [37.422168, -76.406812], [37.422058, -76.406547],
      [37.421872, -76.406392], [37.421717, -76.406211], [37.421448, -76.406030],
      [37.421186, -76.406132], [37.420658, -76.405830], [37.420328, -76.405371],
      [37.419700, -76.404220], [37.419409, -76.404346], [37.418845, -76.404211],
      [37.418608, -76.403204], [37.418547, -76.404976], [37.418421, -76.405516],
      [37.418280, -76.406629], [37.418290, -76.407025], [37.418132, -76.408074],
      [37.418147, -76.409089], [37.418186, -76.409639], [37.417983, -76.410625],
      [37.418111, -76.411128], [37.4181, -76.4116], [37.4223, -76.4116]
    ];

    const perimeterPoly = L.polygon(communityPerimeterCoords, {
      color: '#eab308', // Amber/Yellow matching user highlight
      weight: 3.5,
      dashArray: '8, 6',
      fillColor: '#fef08a',
      fillOpacity: 0.08
    }).addTo(map);

    perimeterPoly.bindPopup(`
      <div class="p-1.5 space-y-1">
        <div class="font-bold text-sm text-amber-900 flex items-center gap-1.5">
          <i class="fa-solid fa-shield-halved text-amber-600"></i>
          Community Flood Monitoring Zone
        </div>
        <div class="text-xs text-slate-700 font-medium">Mobjack Bay Estates &amp; Blackwater Peninsula</div>
        <div class="text-[11px] text-slate-500">Enclosing Daniel Ave, Bayshore Ave, River Rd, and interior connecting cross streets.</div>
        <div class="text-[11px] font-mono text-slate-600 bg-amber-50 p-1 rounded border border-amber-200">Calibrated to USGS 1-meter LiDAR on dry land.</div>
      </div>
    `);

    // 2. Community Micro-Topography Land Elevation Zones (100% on Dry Land — Seamless Tiling, Zero Gaps, Zero in Water)
    const communityZones = [
      {
        name: "Bayshore Waterfront Ditches & Shoreline Swales",
        elev: 3.99,
        desc: "Lowest swales and roadside ditch culverts along Bayshore Ave. First to overflow at 3.99 ft.",
        coords: [
          [37.4184, -76.4116], [37.4184, -76.4092], [37.4185, -76.4073],
          [37.4186, -76.4054], [37.4186, -76.4047], [37.4187, -76.4038],
          [37.418608, -76.403204], [37.418547, -76.404976], [37.418421, -76.405516],
          [37.418280, -76.406629], [37.418290, -76.407025], [37.418132, -76.408074],
          [37.418147, -76.409089], [37.418186, -76.409639], [37.417983, -76.410625],
          [37.418111, -76.411128], [37.4181, -76.4116], [37.4184, -76.4116]
        ]
      },
      {
        name: "Lower Residential Blocks (Allview / Hobday / New Little St South)",
        elev: 4.15,
        desc: "Southern residential parcels and lower cross street dips (1 to 4 inches standing water).",
        coords: [
          [37.4194, -76.4116], [37.4194, -76.4054],
          [37.4186, -76.4054], [37.4185, -76.4073], [37.4184, -76.4092],
          [37.4184, -76.4116]
        ]
      },
      {
        name: "Daniel Ave Central Spine & Julian St (Benchmark Corridor)",
        elev: 4.40,
        desc: "Primary community artery & Observation Benchmark. Sedans blocked when water exceeds 4 inches.",
        coords: [
          [37.4206, -76.4116], [37.4206, -76.4070], [37.420658, -76.405830],
          [37.420328, -76.405371], [37.419700, -76.404220], [37.419409, -76.404346],
          [37.418845, -76.404211], [37.418608, -76.403204],
          [37.4187, -76.4038], [37.4186, -76.4047], [37.4186, -76.4054],
          [37.4194, -76.4054], [37.4194, -76.4116]
        ]
      },
      {
        name: "Upper Residential Grounds & Northern Lots",
        elev: 4.60,
        desc: "Elevated residential lawns and northern lots along Daniel Ave. Do not enter flooded roads, regardless of vehicle clearance.",
        coords: [
          [37.4223, -76.4116], [37.4223, -76.4095], [37.4222, -76.4070],
          [37.4206, -76.4070], [37.4206, -76.4116]
        ]
      },
      {
        name: "Ridge High Ground Pads & Northern Home Footprints",
        elev: 4.90,
        desc: "Elevated building footprint and highest ground along community ridge north of River Road. Safe from moderate tides.",
        coords: [
          [37.4222, -76.4070],
          [37.422202, -76.407005], [37.422168, -76.406812], [37.422058, -76.406547],
          [37.421872, -76.406392], [37.421717, -76.406211], [37.421448, -76.406030],
          [37.421186, -76.406132], [37.420658, -76.405830],
          [37.4206, -76.4070]
        ]
      }
    ];

    // 3. Community Street Network Centerlines with Verified Street Names & On-Map Labels
    const communityStreetData = {
      "Bayshore Ave": {
        fullName: "Bayshore Avenue",
        elev: 3.75,
        desc: "Southern waterfront roadway. West & east dips flood first.",
        coords: [
          [37.418612, -76.405419], [37.41858, -76.405771], [37.418556, -76.406277],
          [37.418525, -76.406948], [37.41852, -76.406995], [37.418469, -76.407802],
          [37.418451, -76.408076], [37.418417, -76.408605], [37.418403, -76.409227]
        ]
      },
      "Julian St": {
        fullName: "Julian Street",
        elev: 3.78,
        desc: "Connecting street between Daniel Ave and Bayshore Ave.",
        coords: [
          [37.420307, -76.407368], [37.419501, -76.407203], [37.419026, -76.407095],
          [37.41852, -76.406995]
        ]
      },
      "Mobjack St": {
        fullName: "Mobjack Street",
        elev: 3.82,
        desc: "Eastern connector between Daniel Ave/River Rd and Bayshore Ave.",
        coords: [
          [37.420142, -76.405689], [37.420096, -76.405699], [37.420036, -76.405699],
          [37.419961, -76.405691], [37.418612, -76.405419]
        ]
      },
      "Daniel Ave": {
        fullName: "Daniel Avenue",
        elev: 4.40,
        desc: "Main community spine. Primary Observation Benchmark at 4.40 ft.",
        coords: [
          [37.418612, -76.405419], [37.418614, -76.405388], [37.418638, -76.405025],
          [37.41864, -76.404743], [37.418698, -76.404708], [37.419085, -76.404812],
          [37.41964, -76.405232], [37.420138, -76.40569], [37.420183, -76.406550],
          [37.420307, -76.407368], [37.42026, -76.408129], [37.420215, -76.408918],
          [37.420186, -76.409627], [37.420128, -76.410866], [37.42012, -76.411600]
        ]
      },
      "Allview St": {
        fullName: "Allview Street",
        elev: 4.13,
        desc: "Western interior cross street. Shallow puddling above 4.13 ft.",
        coords: [
          [37.418403, -76.409227], [37.418605, -76.409328], [37.419033, -76.409405],
          [37.419515, -76.409495], [37.420186, -76.409627]
        ]
      },
      "River Rd (at Daniel Ave)": {
        fullName: "River Road (at Daniel Ave)",
        elev: 3.59,
        desc: "Northern shoreline access road. Critical intersection at Daniel Ave dips ~2 inches lower than Bayshore (3.59' MLLW / 1.95' NAVD88); floods first.",
        coords: [
          [37.420183, -76.406550], [37.420375, -76.406297], [37.420803, -76.406602]
        ]
      },
      "River Rd (North Ridge)": {
        fullName: "River Road (North Ridge)",
        elev: 4.53,
        desc: "Elevated northern ridge road (4.53' MLLW / 2.89' NAVD88). Sits high along residential pads; remains passable during moderate tides.",
        coords: [
          [37.420803, -76.406602], [37.421278, -76.406765], [37.421438, -76.406817],
          [37.421918, -76.407001], [37.421975, -76.407028]
        ]
      },
      "Hobday St": {
        fullName: "Hobday Street",
        elev: 4.22,
        desc: "Interior cross street between Daniel Ave & Bayshore Ave.",
        coords: [
          [37.42026, -76.408129], [37.419952, -76.408083], [37.4194, -76.407984],
          [37.418841, -76.407868], [37.418469, -76.407802]
        ]
      },
      "New Little St": {
        fullName: "New Little Street",
        elev: 4.23,
        desc: "Interior cross street rising towards Daniel Ave northern ridge.",
        coords: [
          [37.420215, -76.408918], [37.419698, -76.408835], [37.419093, -76.408721],
          [37.418767, -76.40865], [37.418417, -76.408605]
        ]
      },
      "Matthews St": {
        fullName: "Matthews Street",
        elev: 3.75,
        desc: "North residential access off Daniel Ave. Dips at entrance to match Bayshore flood levels (3.75' MLLW / 2.11' NAVD88).",
        coords: [
          [37.420307, -76.407368], [37.420319, -76.40717], [37.419648, -76.407127]
        ]
      },
      "Bunny Rabbit Ln": {
        fullName: "Bunny Rabbit Lane",
        elev: 4.45,
        desc: "Western community boundary road on elevated ridge.",
        coords: [
          [37.420128, -76.410866], [37.419844, -76.410825], [37.41937, -76.410734],
          [37.418645, -76.410585], [37.418322, -76.410533]
        ]
      }
    };

    let zoneLayers = [];
    let streetLayers = [];

    function renderCommunityMap(stageVal, streetAssessment = null) {
      const unknownStage = stageVal == null || !Number.isFinite(stageVal);
      zoneLayers.forEach(l => map.removeLayer(l));
      zoneLayers = [];
      streetLayers.forEach(l => map.removeLayer(l));
      streetLayers = [];

      // 1. Render Elevation Zones (Dry land)
      communityZones.forEach(z => {
        let color = '#10b981'; // Green
        let depthIn = 0;
        let statusTxt = unknownStage ? 'Unknown — data unavailable' : 'No modeled tidal inundation';
        if (unknownStage) color = '#64748b';

        if (!unknownStage && stageVal >= z.elev) {
          depthIn = Math.round((stageVal - z.elev) * 12 * 10) / 10;
          if (depthIn < 4) {
            color = '#f59e0b'; // Yellow / Nuisance
            statusTxt = `Nuisance Water (${depthIn}" deep)`;
          } else if (depthIn < 8) {
            color = '#ea580c'; // Orange / Moderate
            statusTxt = `Submerged (${depthIn}" deep) - Sedans Blocked`;
          } else {
            color = '#dc2626'; // Red / Severe
            statusTxt = `Severe Inundation (${depthIn}" deep)`;
          }
        } else if (!unknownStage && z.elev - stageVal < 0.25) {
          color = '#f59e0b';
          statusTxt = 'Caution: Water within 3 inches of bank';
        }

        const poly = L.polygon(z.coords, {
          color: color,
          weight: 1.5,
          fillColor: color,
          fillOpacity: 0.45
        }).addTo(map);

        poly.bindPopup(`
          <div class="p-1.5 space-y-1">
            <div class="font-bold text-sm text-slate-900">${z.name}</div>
            <div class="text-xs text-slate-600 font-medium">${z.desc}</div>
            <div class="text-xs font-mono text-slate-500">LiDAR Ground Invert: ${z.elev}' MLLW (${(z.elev - 1.64).toFixed(2)}' NAVD88)</div>
            <div class="text-xs font-bold pt-1 border-t border-slate-100" style="color: ${color}">Status: ${statusTxt}</div>
          </div>
        `);
        zoneLayers.push(poly);
      });

      // 2. Render Street Corridors with Permanent On-Map Labels
      const normName = s => String(s || '').toLowerCase()
        .replace(/(ave|avenue)/g, 'ave')
        .replace(/(st|street)/g, 'st')
        .replace(/(rd|road)/g, 'rd')
        .replace(/(ln|lane)/g, 'ln')
        .trim();

      const lookupAssessment = (shortName, fullName) => {
        if (!streetAssessment) return null;
        if (streetAssessment[shortName]) return streetAssessment[shortName];
        if (fullName && streetAssessment[fullName]) return streetAssessment[fullName];
        const target1 = normName(shortName);
        const target2 = normName(fullName);
        for (const [k, v] of Object.entries(streetAssessment)) {
          const kn = normName(k);
          if (kn === target1 || kn === target2) return v;
        }
        return null;
      };

      for (const [stName, stData] of Object.entries(communityStreetData)) {
        const fullTitle = stData.fullName || stName;
        let stColor = '#059669'; // Emerald
        let stDepth = 0;
        let stStatus = unknownStage ? 'Unknown — data unavailable' : 'No modeled tidal inundation';
        if (unknownStage) stColor = '#64748b';

        if (!unknownStage && stageVal >= stData.elev) {
          stDepth = Math.round((stageVal - stData.elev) * 12 * 10) / 10;
          if (stDepth < 3.5) {
            stColor = '#d97706'; // Amber
            stStatus = `Caution: Puddles / Ditch Full (${stDepth}")`;
          } else if (stDepth < 7.5) {
            stColor = '#ea580c'; // Orange
            stStatus = `Flooded Road — Do Not Drive (${stDepth}")`;
          } else {
            stColor = '#dc2626'; // Red
            stStatus = `Critical — Impassable Deep Water (${stDepth}")`;
          }
        }

        const assessment = lookupAssessment(stName, stData.fullName);
        if (assessment) {
          stDepth = assessment.depth_in;
          stStatus = escapeHTML(assessment.status);
          stColor = ({ GREEN: '#059669', YELLOW: '#d97706', ORANGE: '#ea580c', RED: '#dc2626', UNKNOWN: '#64748b' })[assessment.code] || '#64748b';
        }
        const line = L.polyline(stData.coords, {
          color: stColor,
          weight: 5,
          opacity: 0.9,
          lineJoin: 'round'
        }).addTo(map);

        line.bindPopup(`
          <div class="p-1.5 space-y-1">
            <div class="font-bold text-sm text-slate-900 flex items-center gap-1.5">
              <i class="fa-solid fa-road text-slate-500"></i> ${escapeHTML(fullTitle)}
            </div>
            <div class="text-xs text-slate-600">${escapeHTML(stData.desc)}</div>
            <div class="text-xs font-mono text-slate-500">Elevation: ${stData.elev}' MLLW (${(stData.elev - 1.64).toFixed(2)}' NAVD88)</div>
            <div class="text-xs font-bold pt-1 border-t border-slate-100" style="color: ${stColor}">Live Passability: ${stStatus}</div>
          </div>
        `);
        streetLayers.push(line);
      }
    }

    // Initial render with current conditions
    renderCommunityMap(floodData.status.data_quality.current_available ? Number(curr.ware_river_stage_mllw_ft) : null, curr.community_streets);

    // Toggle button handlers
    const btnCurrent = document.getElementById('btn-map-current');
    const btnPeak = document.getElementById('btn-map-peak');

    btnCurrent.addEventListener('click', () => {
      btnCurrent.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnCurrent.classList.remove('text-slate-600');
      btnPeak.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnPeak.classList.add('text-slate-600');
      renderCommunityMap(floodData.status.data_quality.current_available ? Number(curr.ware_river_stage_mllw_ft) : null, curr.community_streets);
    });

    btnPeak.addEventListener('click', () => {
      btnPeak.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnPeak.classList.remove('text-slate-600');
      btnCurrent.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnCurrent.classList.add('text-slate-600');
      const timeline = floodData.status.forecast_hourly_timeline || floodData.forecast || [];
      const peakRow = timeline.find(row => row.timestamp_local === outl.peak_hazard_time_local);
      renderCommunityMap(floodData.status.data_quality.forecast_available && peakRow ? Number(peakRow.forecast_stage_mllw_ft) : null, peakRow?.community_streets);
    });

    // Quick Zoom Button Handlers
    const btnZoomComm = document.getElementById('btn-zoom-community');
    const btnZoomProp = document.getElementById('btn-zoom-property');
    const btnZoomCounty = document.getElementById('btn-zoom-county');

    if (btnZoomComm) {
      btnZoomComm.addEventListener('click', () => {
        btnZoomComm.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
        btnZoomComm.classList.remove('text-slate-600');
        if (btnZoomProp) {
          btnZoomProp.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomProp.classList.add('text-slate-600');
        }
        if (btnZoomCounty) {
          btnZoomCounty.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomCounty.classList.add('text-slate-600');
        }
        map.fitBounds(perimeterPoly.getBounds().pad(0.06), { duration: 1.2 });
        perimeterPoly.openPopup();
      });
    }

    if (btnZoomProp) {
      btnZoomProp.addEventListener('click', () => {
        btnZoomProp.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
        btnZoomProp.classList.remove('text-slate-600');
        if (btnZoomComm) {
          btnZoomComm.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomComm.classList.add('text-slate-600');
        }
        if (btnZoomCounty) {
          btnZoomCounty.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomCounty.classList.add('text-slate-600');
        }
        map.flyTo([37.420183, -76.406550], 16, { duration: 1.2 });
        benchmarkMarker.openPopup();
      });
    }

    if (btnZoomCounty) {
      btnZoomCounty.addEventListener('click', () => {
        btnZoomCounty.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
        btnZoomCounty.classList.remove('text-slate-600');
        if (btnZoomComm) {
          btnZoomComm.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomComm.classList.add('text-slate-600');
        }
        if (btnZoomProp) {
          btnZoomProp.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomProp.classList.add('text-slate-600');
        }
        map.flyTo([37.28, -76.38], 10, { duration: 1.2 });
      });
    }

    // 2. Water-level chart with uncalibrated scenarios
    const ctx = document.getElementById('hydrographChart').getContext('2d');
    const labels = fcst.map(r => {
      const d = r.timestamp_local || '';
      return d ? d.slice(5,10) + ' ' + (d.split(' ')[1] || '').slice(0,5) : d;
    });
    const stageData = fcst.map(r => r.forecast_stage_mllw_ft === "" || r.forecast_stage_mllw_ft == null ? null : Number(r.forecast_stage_mllw_ft));
    const stageDataQ10 = fcst.map(r => r.forecast_stage_q10_ft === "" || r.forecast_stage_q10_ft == null ? null : Number(r.forecast_stage_q10_ft));
    const stageDataQ90 = fcst.map(r => r.forecast_stage_q90_ft === "" || r.forecast_stage_q90_ft == null ? null : Number(r.forecast_stage_q90_ft));
    const rainData = fcst.map(r => parseFloat(r.rain_forecast_hourly_in || 0));
    const thresholdData = fcst.map(() => 3.99);

    const dayAndPeak = {
      id: 'dayAndPeak',
      beforeDatasetsDraw(chart) {
        const area = chart.chartArea; if (!area) return;
        const x = chart.scales.x, c = chart.ctx;
        const step = stageData.length > 1 ? (x.getPixelForValue(1) - x.getPixelForValue(0)) : 10;
        c.save();
        c.fillStyle = 'rgba(239, 68, 68, 0.10)';
        let start = null;
        for (let i = 0; i <= stageData.length; i++) {
          const wet = i < stageData.length && stageData[i] != null && stageData[i] >= 3.99;
          if (wet && start === null) start = i;
          if (!wet && start !== null) {
            const x0 = x.getPixelForValue(start) - step / 2, x1 = x.getPixelForValue(i - 1) + step / 2;
            c.fillRect(Math.max(area.left, x0), area.top, Math.min(area.right, x1) - Math.max(area.left, x0), area.bottom - area.top);
            start = null;
          }
        }
        c.restore();
      },
      afterDatasetsDraw(chart) {
        const area = chart.chartArea; if (!area) return;
        const x = chart.scales.x, y = chart.scales.y, c = chart.ctx;
        c.save();
        c.strokeStyle = 'rgba(100, 116, 139, 0.55)'; c.fillStyle = '#475569';
        c.font = '600 11px sans-serif'; c.setLineDash([4, 4]);
        fcst.forEach((r, i) => {
          const parts = (r.timestamp_local || '').split(' ');
          if (i === 0 || (parts[1] || '').slice(0, 2) === '00') {
            const px = x.getPixelForValue(i);
            if (i > 0) { c.beginPath(); c.moveTo(px, area.top); c.lineTo(px, area.bottom); c.stroke(); }
            const day = new Date((parts[0] || '') + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'short' });
            c.fillText(day, px + 4, area.top + 12);
          }
        });
        c.setLineDash([]);
        let pi = -1;
        stageData.forEach((v, i) => { if (v != null && (pi < 0 || v > stageData[pi])) pi = i; });
        if (pi >= 0) {
          const px = x.getPixelForValue(pi), py = y.getPixelForValue(stageData[pi]);
          c.fillStyle = '#b91c1c'; c.beginPath(); c.arc(px, py, 5, 0, Math.PI * 2); c.fill();
          const label = 'Peak ' + stageData[pi].toFixed(1) + ' ft';
          const w = c.measureText(label).width;
          c.font = '700 12px sans-serif';
          c.fillText(label, Math.min(Math.max(px - w / 2, area.left), area.right - w - 4), Math.max(area.top + 28, py - 10));
        }
        c.restore();
      }
    };

    new Chart(ctx, {
      type: 'line',
      plugins: [dayAndPeak],
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Upper scenario (uncalibrated)',
            data: stageDataQ90,
            borderColor: 'rgba(2, 132, 199, 0.35)',
            borderDash: [3, 3],
            borderWidth: 1.5,
            pointRadius: 0,
            fill: false,
            tension: 0.35,
            yAxisID: 'y'
          },
          {
            label: 'Uncalibrated Scenario Band',
            data: stageDataQ10,
            borderColor: 'rgba(2, 132, 199, 0.35)',
            borderDash: [3, 3],
            borderWidth: 1.5,
            pointRadius: 0,
            fill: '-1', // fills to dataset 0 (stageDataQ90)
            backgroundColor: 'rgba(2, 132, 199, 0.15)',
            tension: 0.35,
            yAxisID: 'y'
          },
          {
            label: 'NOAA NWPS Stage (ft MLLW)',
            data: stageData,
            borderColor: '#0284c7',
            backgroundColor: 'transparent',
            fill: false,
            tension: 0.35,
            borderWidth: 2.8,
            pointRadius: 2,
            pointHoverRadius: 5,
            yAxisID: 'y'
          },
          {
            label: 'Flood Threshold (3.99 ft)',
            data: thresholdData,
            borderColor: '#ef4444',
            borderWidth: 2,
            borderDash: [5, 5],
            fill: false,
            pointRadius: 0,
            yAxisID: 'y'
          },
          {
            type: 'bar',
            label: 'Hourly Rain (in)',
            data: rainData,
            backgroundColor: 'rgba(14, 165, 233, 0.4)',
            yAxisID: 'y1'
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { position: 'top', labels: { boxWidth: 12, font: { size: 11 } } }
        },
        scales: {
          x: { grid: { display: false }, ticks: { maxTicksLimit: 12, font: { size: 10 } } },
          y: {
            title: { display: true, text: 'Stage (ft MLLW)', font: { size: 11 } },
            min: 1.0,
            max: Math.max(5.5, Math.ceil(Math.max(...stageDataQ90, ...stageData, 4.5))),
            grid: { color: '#f1f5f9' }
          },
          y1: {
            position: 'right',
            title: { display: true, text: 'Rain (in)', font: { size: 11 } },
            min: 0,
            max: 2.0,
            grid: { display: false }
          }
        }
      }
    });
