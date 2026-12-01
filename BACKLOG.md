# BACKLOG — PulseNest

Quick inbox for ideas that pop up mid-session. Jot one line and move on — do not
stop to flesh it out here.

**How to use**
- Add a bullet under _Inbox_ the moment an idea appears: `- [ ] the idea`.
- Optional second line for context if the one-liner is not enough.
- Keep it raw. This is a capture buffer, not a spec.

**Triage (end of session)**
Claude reviews _Inbox_ at the end of each session and, for each item:
- Promotes survivors to a task memory (`project_*_task.md`) or a `conversation_log.md` decision.
- Deletes the ones that no longer make sense.
- Marks handled items done (`- [x]`) here, or removes them once promoted.

Anything already promoted lives in the memory system — this file only holds what
has not been triaged yet.

---

## Inbox

<!-- Add new ideas below. One line each; optional indented context line. -->
- [ ] **Abiertos que solo constaban en el log o en la memoria (cruce del 2026-12-01; Alex: «sí, al backlog»).** Cada uno con su fuente; ninguno es nuevo.
	1. **Detector de HR1 para la librería** (decisión de Alex, 2026-11-16): mirar THR / SSF / TERMA en HR1LAB y decidir entre `HR1_SSF` + R0 (filtro 15 Hz / 0,3 Hz, THR fuera, API incompatible) o la alternativa conservadora THR 0,5. Informe `docs/hr1_methods_20261116.md`. Quedan también F5 (plantillas neonatales; depende de la credencial de PhysioNet, que tramita Alex) y F6.
	2. **`HR3_SAC`: seis decisiones del informe del 2026-11-14**, con el dato del 2026-11-25: fuera de muestra publica mal 0,3 / 6,3 / 12,9 % sin su puerta (SUBJ12/13/14); decidido «solo con su puerta».
	3. **Detector de artefactos separado y PI-METHOD-3** (2026-11-23): cinco decisiones en `docs/pi_artifact_detector_proposal_20261123.md` §6; nada medido. El 2026-11-25 se suma el coste de `HOLD_PULSE`: SpO2 retenida el 25-48 % del tiempo con la sonda puesta.
	4. **Fase «entre familias» de la frecuencia de pulso** (2026-11-13: árbitro, memoria entre ventanas, puerta de pulso con nombre propio, frecuencia mostrada) y **paso 2 de las magnitudes de pantalla** (spec de la librería §10.10).
	5. **Estudio bibliográfico de HR** (`docs/pulse_rate_methods_survey_20261123.md`): acciones 1 a 3 (puntuar HR2/HR3 en MIMIC PERform neonatal; tramos de 200 a 240 lpm; prematuros como conjunto reservado) y la opinión legal sobre Covidien US 9,314,209.
	6. **Análisis conjunto de los SQI de HR3, PI y SpO2** (2026-10-27): plan C (cifras de PI y procedencia de 0,5 / 2,0 %) y plan G (error frente a PI, r, HR3_SQI). Ninguno ejecutado. Dato nuevo del 2026-12-01: r cruza 0,8 con PI 0,5-0,7 %, donde el SQI de SpO2 llega a 0.
	7. **Informe Masimo/Nellcor, recomendaciones 2 a 7** (`docs/masimo_nellcor_spo2_prior_art.md`, 2026-10-27): sin decidir.
	8. **Lecciones de Blaney 2026** (2026-10-27): cuáles ejecutar y en qué orden; la 2 (retardo por sesión) enlaza con el retraso medido el 2026-12-01.
	9. **Orientación de la sonda: emisor en la uña o en el pulpejo** (decisión de Alex desde el 2026-10-14; la ISO 80601-2-61:2026 pone el emisor en la uña). No está en `docs/hospital_runbook.md`.
	10. **Ediciones propuestas tras leer Maxim AN 6845** (2026-10-27): sin aplicar en `docs/spo2_r_curves.md` ni en `docs/r_curve_calibration_survey.md`.
	11. **Sesgo de R/SpO2 tras un cambio de RF** (medido 2026-10-08): excluir bloques tras el cambio o compensar los filtros; sin decidir. Y **separar DC_sub de DC_R** (nombres acordados el 2026-09-30).
	12. **Fallo: el conversor no lee el sitio de la sonda de referencia.** `tools/pulsenest_convert.py` 205 lee `ref.get("site")`; el grabador lee `probe-site` del TOML (`tools/pulsenest_recorder.py` 2045). Hallazgo lateral del 2026-10-27.
	13. **`udp_multiboard_test` 98/100:** dos fallos del modo READ-ONLY del hub (2026-11-16, «tarea aparte»).
	14. **Ráfaga del 2G en la V19** y documento de los picos para Pablo (2026-11-20: una captura, la ráfaga sigue, LED1 hasta −19,7 %).
	15. **División de OT por corriente de LED 0 sin guarda** (`incunest_afe4490.cpp` 1584-1585; el setter admite 0,0 mA; auditoría del 2026-07-16). **Sondear `DIAG_EN`** en vez de esperar un tiempo fijo (2026-06-08, sin implementar). **Tooltip «ADZ»** en SIGNAL STATS (2026-06-05).
	16. **Captura de banco con el MS100 a 35-55 lpm** (propuesta el 2026-11-14 y 15; opera Alex). Ojo: Alex invalidó el 2026-11-16 la meseta de 30 bpm del MS100 y el 2026-12-01 aparcó el MS100 para la prueba de Pulse Amp; confirmar con él si esta captura sigue teniendo sentido.
	17. **«Immutable releases»** en el repo de la librería (acción de Alex en la web de GitHub, 2026-10-30). **Prueba de corrientes de LED con el MSC15** cuando esté disponible (2026-11-27).
	18. **Sin revisar:** unas 45 líneas de este Inbox (de «Cuando un PROBE_SATURATING…» a «más sesiones MS100») no tienen casilla ni fecha y algunas ya están hechas o superadas (subir `rsqm_ot_thr`: hecho dos veces, 250 ppm desde la v0.115; CF↔RF: cerrado en v0.68/v0.70; autocalibración de RF: medida el 2026-10-08; rojo de la Medle «~668 nm»: corregido a 663 nm el 2026-11-27). Triarlas es decisión de Alex.
- [ ] **R-METHOD-2 lee de más con perfusión baja: confirmar en el simulador MS100** (2026-11-30, a raíz de la sospecha de Alex sobre el PI).
	Medido en su dedo (`docs/apnea_low_perfusion_20261130.md`): con PI 0,5-1,5 % R es menor que con PI 4-7 % a la misma referencia, y la recta lee 0,4 a 3,5 puntos más; la diferencia sigue a la correlación r de la regresión (atenuación de la pendiente por ruido en el regresor; candidata ya citada en rationale §18, sin medir hasta ahora). No demostrado: los oxímetros de referencia también estaban en perfusión baja. Prueba limpia, sin referencia: MS100 a SpO2 fija (90 y 97 %), Pulse Amp de 20 % a 0,1 %, grabar R y r; R no debe moverse. Añadir a la sesión de simulador del punto 2 de «Curva R / MS100». Si se confirma: alternativas del estimador al rationale §17.
	**APARCADA la prueba del MS100 (Alex, 2026-12-01):** no se fía de un simulador de señales sintéticas y lógica desconocida; además el menú Amplitude vuelve a Pulse Amp 3 % al salir. Sustituida por la mezcla en el ordenador de pulso real y ruido real sin pulso, pasada por la librería: `experiments/pulse_noise_mix_20261201.py`. Ensayos de dos manos: `docs/two_hand_crossover_20261130.md`.
- [ ] **Comprobar el retraso con el que llega un cambio de SpO2 según la perfusión, y rehacer la comparación entre manos sin él** (2026-12-01, hipótesis de Alex). **(1) hecho el 2026-12-01:** el retraso no lo explica (caída alineada 1,7-3,8 puntos; informe §2b). Queda (2) y una pregunta nueva: la mano que se calienta lee 2-3 puntos de más con PI 1,5-2,7 % y r ≥ 0,98, y la que se enfría no (¿temperatura de la sonda, reperfusión, deriva?).
	Primera medida (`docs/low_perfusion_estimator_and_delay_20261201.md` §2): retraso entre manos 0 ± 3 s con PI ≥ 2 %, 9-17 s con PI 1-1,9 %, 31-39 s con PI 0,5-1,1 % (un adulto, mano con hielo). Falta: (1) rehacer la diferencia de SpO2 entre manos del ensayo cruzado alineando cada tramo con su retraso, o en tramos sin apneas, para saber cuánto de los 1,3-4,3 puntos es retraso y no nivel; (2) repetirlo en otra sesión. En un neonato con una sola sonda no hay comparación que distorsionar y se espera un retraso mucho menor (Alex); sin medir.
- [ ] **Repetir la sesión de apneas a perfusión normal** (2026-11-30): las dos del 30-nov no son evaluables para el doblez (un nivel y ninguno por debajo de 95 %). Lista: `docs/apnea_breath_hold_checklist.md`.
- [ ] **Analizar si el redondeo de SpO2 para la pantalla, entre 99 y 100 %, debe ser a la baja en vez de al entero más próximo** (2026-11-30, Alex).
	Motivo: ver el SpO2 clavado en 100 % de forma continua (en adultos) genera mucha desconfianza en la veracidad de la medida. Contexto para el análisis: la librería entrega el valor sin redondear (spec: el redondeo es del consumidor), así que afecta a `pulsenest_lab.py` y al HMI de IncuNest; el 100 % en adultos viene sobre todo del exceso de la curva (+1,3 a +3,4 puntos sin tope sobre la referencia combinada, `docs/apnea_r_slope_20261129.md`) y del tope `spo2_clamp_margin`, de modo que el redondeo solo cambia lo que se ve entre 99,0 y 99,99. Mirar qué hacen los fabricantes (truncar, redondear, tope en 99 o 100) y la ISO 80601-2-61 antes de proponer.
- [ ] **Curva R / MS100, pendientes del 2026-11-28 en orden de trabajo (Alex: «elige el orden que tú decidas»).** Detalle y números: `docs/spo2_r_curves.md` (sección final) y rationale §18.
	1. **¿La curva R debe dejar de ser una recta? Y qué pendiente tiene arriba.** Con los datos que ya hay (siete bebés + barrido MS100 del 19-oct), sin medir nada: ¿se doblan los datos neonatales por encima del 95 % como las tablas del simulador? Incluye decidir qué ajuste de SUBJ08+09 es el bueno (servida 39,1; rehecha con confianza del OCR ≥ 0,9, 34,9; el MS100 da ~31 puntos por unidad de R entre 92 y 96 %): comprobar si las lecturas de OCR de confianza 0,5 son peores. Propuesta con criterio antes de medir; informe `.md`. **HECHO 29-nov (`docs/r_curve_shape_20261129.md`):** no se dobla (cociente arriba/abajo 0,95; criterio 1,15); la recta se queda. Pendiente con un desplazamiento por bebé: 36,0 (servida 39,13), ~1 punto de menos a 88-91 %. El filtro de confianza del OCR se queda. **Decisión de Alex:** mover la pendiente hacia 36 en el próximo ajuste y ajustar con un desplazamiento por sujeto en vez de mezclar. **NO CERRADO (Alex, 29-nov):** queda como «recta suficiente entre 88 y 99 %; forma abierta fuera» (las tablas del MS100 son curvas y por debajo del 85 % la recta leería de más en hipoxia). Siguientes pasos: (a) ajustar a los bebés una curva con la forma del simulador o de la teoría, con solo posición y escala libres, y compararla con la recta (sin medir nada; criterio antes de mirar); (b) tercera sesión de apneas de Alex con diseño nuevo: más tiempo por debajo de 95 %, bajadas lentas, los cuatro oxímetros grabados en continuo, notas de inicio y fin tecleadas, tarjetas 87:A4 / 82:5C / 74:4C (la 88:50 es de IncuNest). Las apneas de octubre no son evaluables para esto (solo dos niveles útiles por debajo de 95 %). Gráficas: `experiments/r_curve_scatter_20261129.py`. **(a) HECHO 30-nov (`docs/r_curve_form_fit_20261130.md`):** entre 88 y 99 % los bebés no distinguen una recta de la curva del simulador ni de Beer-Lambert (diferencias de 0,03 puntos); solo descartan la cuadrática de Maxim. Por debajo de 85 % las formas compatibles se separan ±2 puntos a 80 % y ±3,5 a 75 %: hacen falta datos por debajo de 88 %. **(b) HECHO 29-nov (`docs/apnea_r_slope_20261129.md`):** con la referencia combinada de tres oxímetros, en el dedo adulto la pendiente es 35-43 en 90-94 % y 29-33 en 95-99 % (18-24 % menos en 95-99 %): se dobla; la evidencia está en los valles. Falta repetirla (snapshots desde el primer minuto). Lista de apneas revisada el 30-nov.
	2. **Inyectar una R arbitraria con «R-Value Set» del MS100** y barrer R sin tablas: calibra la escala de R de la librería contra la del simulador y dice de dónde sale el factor 1,045 (1,4 puntos a 90 %; medido solo con «Nellcor» y a una perfusión). Repetir a dos o tres Pulse Amp. Opera Alex; propuesta de medida antes.
	3. **Completar la tabla «R Value» del MS100:** primero los niveles 96-99 % de las cuatro curvas ya leídas (donde se dobla la curva), después 70-84 %, y por último las otras seis curvas (BCI, Criticare, Datascope, Datex, PMS M1190, Respironics). Lee Alex la pantalla; misma sentada que el punto 2.
	4. **Decisiones de Alex:** R por armónicos (cerrar o mantener como candidata, `docs/r_harmonic_ab_20261128.md`); selección de curva en ejecución solo como herramienta de banco en el firmware de PulseNest (`$SET`, rationale §18 opción E); si el informe de la búsqueda de evidencias neonato/adulto va a `docs/` (sin PDF de terceros).
	5. **Otros 3-5 adultos con la misma sonda Medle** y los oxímetros domésticos de referencia: ¿«los adultos leen 3 de más» o «SUBJ01 lee 3 de más»? En casa, sin hospital.
	6. **Dedo de Alex en el sensor adulto del Mindray N17 con la Medle a la vez** (¿el desfase es la referencia o el sitio?). SIN GARANTÍA (Alex, 28-nov): lo intentará en la próxima visita, pero no depende de él — la sonda es desechable (se gasta al menos una) y hace falta una pantalla libre. No planificar nada que dependa de esta medida.
	7. **Próxima campaña de hospital:** anotar peso del día, grosor del pie en la sonda (calibre o apertura de la pinza) y sitio de nuestra sonda; buscar un bebé a término quieto.
	8. **Con el espectrómetro MSC15, cuando Alex lo tenga:** rojo de la Medle con el AFE a 50 / 25 / 12,5 / 6 mA.
- [x] **R por armónicos del pulso frente a R-METHOD-2, con las medidas nuevas** (2026-11-28, Alex). HECHO 28-nov: no confirmado por un bebé (4 de 7), informe `docs/r_harmonic_ab_20261128.md`; decisión de Alex pendiente. Repetir el A/B del 27-oct (`experiments/r_estimators_ab_20261027.py`, rationale §17) añadiendo SUBJ12, SUBJ13 y SUBJ14 del 25-nov, que ya tienen el monitor leído en todas las fotos. Propuesta de medida antes de medir (criterios fijados de antemano); informe `.md`. Entonces: mejora de 0,1-0,3 en SUBJ09/SUBJ11, igual en SUBJ08, peor en SUBJ10 (movimiento).
- [ ] Grabar una sesión con el simulador MS100 variando lentamente el SpO2 y registrando el valor de la pantalla del simulador (móvil/VideoNest o a mano), para tener pares R↔SpO2 de simulador con R-METHOD-2 (estabilidad de la cadena, no exactitud: ISO EE.4)
	(16-10, Alex; hilo curva R→SpO2 paso 1)
- [x] 5 de las 10 sesiones del 13-10 (desde las 10:51) no llevan instantánea `alg:` (la respuesta `$LCFG?` del hub no llegó al grabador; el hub solo la pide al descubrir la placa). Que el hub la vuelva a pedir hasta tenerla, o que el grabador la pida al abrir sesión; `spo2_bias_analysis.py` la hereda de otra sesión con el mismo `build=` mientras tanto
	(18-10: más grave de lo que parecía: tras un reinicio (OTA) el hub reenvía su `$LCFG` cacheado de ANTES del reinicio y solo vuelve a pedir `$CFG?`; la sesión SUBJ01 grabó `hgac_enable=0` en el `alg:` y el grabador avisó HGAC OFF en rojo mientras el HGAC movía RF (estaba ON). Arreglo: el hub debe pedir `$LCFG?` (y `$TCFG?`) al volver una placa, igual que `$CFG?`)
	(RESUELTO 18-10: el hub ya pedía `$LCFG?` al volver, pero reenviaba la caché vieja y dejaba de reintentar en cuanto llegaba el `$CFG` de arranque; ahora descarta la caché al volver y reintenta hasta tener `$CFG` y `$LCFG` frescos. `$TCFG` viaja pegado a cada `$CFG`; el fw no tiene `$TCFG?`)
- Investigar la evolución de la pigmentación en prematuros (sobre todo pieles oscuras): cuánto y a qué ritmo oscurece el tono Monk en las primeras semanas, y si difiere del nacido a término
	(16-10: `skin` se anota por sesión y en el lado dorsal del sitio de la sonda; falta saber si un valor por sesión basta o hay que modelar la deriva para el análisis de sesgo)
- [x] Añadir a la nomenlatura del proyecto "adc_code" para salidas del ADC (y quizás LSB
  para variaciones/intervalos/errores/tolerancias de adc_code)
  (hecho: convención registrada en la memoria feedback_naming_adc_code_samples; la parte LSB sigue abierta)
- Estudiar el solapamiento entre los estados PROBE_SATURATING y el resto
- Estudiar la posibilidad de cambiar tia_diff por tia (eliminar diff)
- Estudiar por qué para decidir PROBE_SATURATING usamos anyPositiveSaturation/tiaOverFs(FS_V) en vez de GUARD_V  
- Al igual que existe tia_axis, te propongo un adc_axis ( kAdcSatPos, kAdcSatNeg, kAFE_ADC_FS_CODE, kAFE_ADC_FSR, 2096921(actual max), -2096919(actual min)
- La saturación por clipado de las puntas de la señal PPG puede producirse durante un número de muestras inferior a _rsqm_probe_state_min_samples (100 muestras)
- Si RF pasa al valor mínimo (10K) comprobar que ALED1/2 no están saturados, ya que habría que generar una alarma por luz ambiental excesiva (en esta situación bajar ILED no resuelve el problema)
- Estudiar cada cuánto debe actual HGAC
- Estudiar búffer de 10 estadísticos de 1 s (si hace falta más resolución temporal se disminuye 1 s o se divide cada estadístico en otro búffer de 2,3,4,5,... estadísticos)
- En los ficheros de captura aparece "HR3 LPF: 15.00 Hz" en vez de BPF ¿por qué no se filtran las bajas frecuencias?
- Analizar por qué HIGH2 está en tia_axis y HIGH1/LOW1 no lo están
- Analizar la situación RF=10K y aled1/2 
- Propuesta: que la alarma RSQM_DIAG_AMBIENT_HIGH genere un mensaje en el log del script cuando se active o cuando se desactive
- Si la sonda no está aplicada es muy posible que led1/2 estén saturados pero aled1/2 no (si no hay mucha luz ambiental)
	Esta situación actualmente provoca PROBE_SATURATING pero quizás deberíamos etiquetarla como PROBE_NOT_APPLIED.
- la línea incunest_afe440.h:1127 induce a confusión (uint32_t       _rsqm_probe_state_min_samples { 100 }; )	
- Segun claude:  2. El filtro de 500 Hz post-stage2 (~1.6 ms de 5τ) y el acoplamiento CF↔RF en _hgac_change_rf() — ¿se recalcula C_F de forma atómica junto con el
  paso de RF, o queda una ventana desincronizada? Quedó fuera del alcance de hoy.
- Apunta como tarea pendiente: estudiar la posibilidad de anular STAGE2 ya que no la
  usamos (ventajas e inconvenientes)
- whatsapp de Pablo del 14-ago
- [x] La trama $M4 a veces no se envía por defecto (se envía la $M3) — RESUELTO 2026-09-15: era cierto, las placas llevaban un build anterior al cambio M3→M4 (0fdba00); reflasheadas con fw 0.10 (4881ca6), arrancan en $M4
- _spo2_update() resetea constantemente ¿Merece la pena cambiar el código para que resetee sólo cuando es necesario? (ventajas y desventajas/inconvenientes/riesgos)
- Estudiar si la señal DC podría ser utilizada para alguno de los dos siguientes usos:
	1. El Anexo AA de la norma ISO explica que un %mod teóricamente aceptable puede ser clínicamente inútil si el nivel de DC es extremadamente bajo
	2. Detección de Desequilibrio por Pigmentación (Melanina) o Tejido Grueso. Si el DC del Rojo es excesivamente bajo en comparación con el del Infrarrojo debido a una piel oscura, el sistema sabrá que la señal roja es altamente vulnerable al ruido del detector
- Analizar por qué setHR2UpdateInterval recibe omo parámetro un número de muestras en vez de un intervalo de tiempo. Parece que la librería no se autoconfigura con los cambios del sampling rate del AFE.
-HR1current: cómo se ha calculado el factor de decaimiento del máximo/umbral (parece que decae demasiado lengo)
-HR1SSF(Zong): falla a 250 BPM un latido dura 240 ms) la ventana fija de 128 ms (que convoluciona la derivada) no se adapta a valores de HR altos
-HR1TERMA: utiliza dos ventanas de promediado móviles de 0.111 y 0.667 que probablemente no sean adecuadas para HR altas 
- Analizar la posibilidad de que los algoritmos sean adaptativos (sus parámetros) en función de la estimación de HR prevista teniendo en cuenta los resultados previos:
	1. Del propio algoritmo
	2. Del conjunto de todos los algoritmos HR1,HR2,HR3 (sobre todo si coinciden entre ellos)
	3. Una tarea inicial es hacer una lista de los parámetros candidatos a ser adaptativos
	4. Claude comenta que en tecnología médica hay algún principio de independencia entre medidas, pero no sé si aplica en este caso porque siempre estamos hablando de HR
- Utilizar las señales ambientales ALED (por ejemplo su varianza) como de detector de MAs (movement artifacts) para un tratamiento similar al de sensores inerciales/acelerometros que se utiliza en el tratamiento de medidas PPG en wearables
- Creo que habría que subir rsqm_ot_thr (OT threshold para detectar PROBE_APPLIED) porque los dedos pueden llegar a ser muy finos. El inconveniente no sería con sondas tipo brida o pinza, sino con sondas abiertas donde el led y el fotodiodo no quedan enfrentados al quitar el dedo (por ejemplo las desechables)
- Creo que _diag_task_body() también debería incluir PROBE_AMB_SATURATING (quizás todavía se llame PROBE_SATURATING) o mejor aún que sea distinta a PROBE_APPLIED.
- Creo que pequeños movimientos de la sonda bajan el SQI de HR3 de forma innecesaria (pero no estoy seguro)
- Las notas de una captura deben registrar el estado de los parámetros de librería, no solo el de hardware. Hoy las notas se construyen únicamente con la respuesta `$CFG` (`_cfg_listener` ← `_on_cfg_frame_received`), y `$CFG` **no lleva `hgac_enable`** ni el resto de parámetros RSQM/HGAC: eso va en `$LCFG`.
	1. Por qué ahora sí importa: hasta el 2026-09-10 el script forzaba `$SET,hgac_enable,1` en cada reinicio, así que el estado era conocido y constante. Desde que **lo decide la placa** (arranca activo, el script solo lee), una captura podría hacerse con el control de ganancia apagado y **el CSV no lo diría**, salvo indirectamente porque las columnas `FW_RF1_OHM`/`FW_RF2_OHM` no se moverían.
	2. Alcance mínimo: que la captura pida `$LCFG?` al empezar y vuelque la respuesta en las notas, igual que ya hace con `$CFG?` (la casilla de lectura automática existe y está marcada por defecto). Hay que decidir si también al terminar, para detectar un cambio a mitad de captura — el `$CFG` de cierre ya se compara así (`_capture_open_cfg`).
	3. Afecta al set de regresión: `captures/CAPTURE_SET_SPEC.md` §2.3 exige que las columnas `FW_*` sean atribuibles a una configuración. Con HGAC fuera de las notas, esa atribución está incompleta.
	4. Aplica igual a la ventana MULTI CAPTURE (§7.20), que hoy tampoco vuelca `$LCFG` y además graba varias placas, cada una con su propio estado.
- Cambiar el filtro de PPG (0.5-20Hz) de 2º orden a 4º orden.
- Estudiar la posibilidad de que todos los parámetros temporales/frecuenciales se agrupen en distintos sets de configuración:
	- Adultos/jóvenes/niños
	- Neonatos/prematuros
	- Universal (cualquier edad)
	- Adaptativo (dependiente de la HR)
- Hacer lista de parámetros configurables por el operador (ot_thr,iled_max,...)
- PROMPT: dado que las medidas SUBJ08/09 han generado una calibración SpO2(R) tan distinta a la actual, dos preguntas: 1. ¿Deberíamos tener un calibración separada para este grupo de edades? 2. ¿Qué hacen el resto de fabricantes respecto a esto? 3. ¿Qué hacen el resto de fabricantes acerca de tener parametros (tiempos,frecuencias,etc.) específicos por grupos de ddad?
- Hacer un TOP10 de las principales decisiones analizadas en el _rationale.md (rango HR, ot_thr, tiempos de promediado, frecuencias de corte, etc.)
- En el rationale no encuentro cómo se ha decidido el método/criterio de estimaciónde ProbeState
- [x] BUG!!! En el algún caso HGAC pasa a off y la RF1 hace que sature algún canal y ya no detecta APPLIED (todavía no sé reproducir el fallo)
	(RESUELTO 17-10: lib v0.105 puerta HGAC semiabierta en ONLY_LED_SATURATING, solo bajar RF por la EMA lenta; grabador y ventana avisan HGAC OFF en rojo; fw 0.24 compilado, OTA pendiente)
	(17-10, reproducido en el banco y explicado en el código: dedo con RF a 500K → ambos LED saturan → PROBE_ONLY_LED_SATURATING, que isProbeAbsent() clasifica como ausente → la puerta del HGAC se cierra y nadie baja RF: el «open check» v0.90 de la spec §5.6.2/§5.8. Y el HGAC lo apaga LAB CAPTURE con «Disable HGAC during capture» (persistido `disable_hgac=true` en pulsenest_lab.ini); solo lo restaura si sabía que estaba ON y si la captura termina bien; el grabador no lo toca. En hospital: SUBJ08 (23-09) y SUBJ10/11 (13-10, placa 87:A4) grabados con hgac_enable=0 todo el día. Decisión pendiente: discriminante OT en la rama ONLY_LED_SATURATING, o dejar que el HGAC baje RF en ese estado)
- Posible mejora para compensar las tolerancias de las resistencias RF1/RF2: que en algún momento realice un comprobación de dichas tolerancias saltando entre los distintos valores de RF. Por ejemplo, lo más rápido que permitan los tiempos de asentamiento ya que los condensadores a la entrada del ADC probablemente no esperen saltos bruscos entre una muestra y la siguiente. Antes de implementar el algoritmos, estudiar en unas cuantas tarjetas qué tolerancias hay y analizar cómo afectan dichos niveles de tolerancia.
- Creo que hay calculos como las derivadas de R-METHOD-2 que dependen de la frecuencia de muestreo.
  Habría que repensar si estos cálculos los hacemos sobre la señal de 500Hz o de 50Hz, y si tener en cuenta dicho delta(t).
- Medir con un Spectral Analyzer la longitud de onda del led rojo de las sondas Medle con 20 mA y otras intensidades (sólo medimos con 50 mA: unos 668 nm)
- Caracterizar mis pulsioxímetros baratos contra el simulador
- Medir en mi pie (a la vez que en manos)
- Medir en mano fría y mano caliente (Masimo, whitepaper "Assessing the accuracy of pulse oximetry" (docs/masimo_whitepapers/lab4709a...pdf):
    dedos calientes leen 96-97 % y fríos 99-100 % a la misma PaO2, por shunts arteriovenosos abiertos que
    producen "venous pulsations"; por eso la calibración se hace en voluntarios normotérmicos. Cita a
    Schramm 1997.)
- Hacer más sesiones con MS100 utilizando otras R-curve: Masimo, Nihon-Khoden, ...



- (2026-10-22, Alex) Investigar de dónde sale el umbral de 20 % de PI (`spo2_pi_max`). Hoy es el techo del rango
  MOSTRADO por Masimo (0,02-20, LAB-9204A), Mindray (0,05-20, manual BeneVision N) y Nellcor (0,03-20, manual de
  servicio PM-1000N, tabla 2-1 nota 6); ninguno publica su estimador de PI y la ISO 201.3.245 define %mod solo como
  ≈ AC/DC × 100. Preguntas: ¿es un límite fisiológico (vasodilatación en adulto caliente llega a 15-20 en Masimo) o
  de pantalla? ¿Cuánto vale el PI real en nuestros transitorios (sonda al aire: 118 % el 21-oct)? ¿Qué umbral
  separa transitorio de perfusión con nuestro estimador 2√2·RMS?

- [ ] (2026-11-23, Alex) HR1_TERMA: analizar si hace falta el offset alfa (alpha = beta x media de la señal al
  cuadrado, beta = 0,02; `TermaDetector` en `pulsenest/hr1_bench.py`). Según lo que Alex ha leído, evita detectar
  ruido como latidos en tramos planos sin pulso (p. ej. sonda retirada). Comparar con y sin alfa en tramos sin pulso
  (sonda fuera, al aire) y en pulsos de baja amplitud.
	(Ojo al analizarlo: la adaptación causal usa la media ACUMULADA desde el arranque (`cz / cnt`), no la del tramo
	como el artículo offline; tras mucho rato sin pulso esa media va bajando y alfa con ella.)

## Parked

Triaged ideas, deliberately not scheduled: do not implement until Alex asks. (Moved here from
`TODO.md` when it was retired on 2026-10-19.)

- HRV (RMSSD, SDNN, pNN50; LF/HF): necesita instantes de latido más precisos que el cruce de umbral
  y revisar la validez PPG frente a ECG (el PTT añade un retardo variable). Estudio previo: `docs/hrv_prv_normalization_study.md`
- Detección de arritmias (taquicardia, bradicardia, FA, extrasístoles)
- Frecuencia respiratoria a partir de la modulación del PPG (amplitud / línea de base)
- Detector de apneas por la modulación respiratoria del PPG, no por la SpO2 (la SpO2 llega tarde:
  memoria `reference_spo2_detection_delay_chain`)
- Cambios vasculares agudos y elasticidad arterial: PTT, amplitud, área, tiempo de subida del pulso

## Done / promoted

- Plan de contingencia ante el riesgo de posible crash aleatorio de pulsenest_lab.py mientras se mide en un hospital:
	1. [x] Desarrollar una app de captura robusta sin Qt — HECHO 2026-09-20/22: `tools/pulsenest_recorder.py` (`.pnraw` + CSV en vivo, v0.4 por defecto) y su ventana `pulsenest_recorder_gui.py`; conversor `tools/pulsenest_convert.py` reproduce el CSV byte a byte desde el `.pnraw`
	2. [x] Opción de desactivar gráficos — HECHO 2026-09-17 (v1.63, spec §6.5.2): botón PLOTS, cierra y bloquea las 14 subventanas con pyqtgraph; SIGNAL STATS/HW CONFIG/LAB CAPTURE/hub intactos; persiste tras reinicio; `test_pulsenest/disable_plots_test.py` 13/13
- [x] Añadir zoom a VideoNest
- [x] **`esp_wifi_set_ps(WIFI_PS_NONE)`** → APLICADO y MEDIDO 2026-09-10. PulseNest no lo configuraba (defecto Arduino `WIFI_PS_MIN_MODEM`); motherBoard sí, con el comentario *"Mobile hotspots often drop power-saving clients"*. Añadido `WiFi.setSleep(WIFI_PS_NONE)` en `src/main.cpp` tras `WiFi.mode(WIFI_STA)`, flasheado en 16.A y 17.A. **El efecto depende por completo de si la placa está emitiendo**, y se midieron los dos regímenes con `tools/udp_cmd_latency.py` (ida y vuelta de `$CFG?`, ruta de bajada):
	- **Emitiendo 100 datagramas/s, operación normal: no cuesta nada medible.** 16.A p50 19 ms sin el cambio, 16-22 ms con él. Una placa que transmite cada 10 ms casi nunca duerme de verdad y el suelo lo pone el ciclo de 50 ms de `Cmd_Task`.
	- **Radio en reposo** (build con `-DPULSENEST_NO_DATA_STREAM`, misma placa y sesión): modem sleep activo p50 **259 ms**, media 233, con la masa entre 200 y 280 ms, que es el ciclo DTIM del punto de acceso; desactivado p50 **55 ms**, media 38, nada por encima de 63 ms. **Penalización de 4,7× en la mediana.** Eso es lo que compra la llamada.
	- **Consecuencia para F4b:** cualquier placa con el stream apagado paga esos ~250 ms por comando, que es justo el caso de motherBoard cuando el stream PulseNest sea activable a demanda. motherBoard ya lo desactiva; ahora sabemos por qué importa.
	- **Advertencia metodológica:** la 17.A medía 44-47 ms en tres tiradas emitiendo y bajó a 15 ms justo tras flashearla con el cambio. Parecía la prueba y no lo era: flashear también reinicia y reasocia. Reflasheada **sin** el cambio siguió dando 21 ms, luego los 45 ms eran una **asociación degradada** (llevaba horas encendida y se había reasociado sola tras caerse del hotspot). **Una placa con muchas horas de asociación arrastra ~2,5× de latencia de comandos; reiniciarla lo cura.**
	- Segunda razón, no demostrada: estabilidad de asociación. Quita una variable de las caídas de la 17.A del 2026-09-09; juzgarlo pide una sesión larga.
	- Queda en el fuente la compuerta `#ifdef PULSENEST_NO_DATA_STREAM` (inerte por defecto, solo banco) que hizo posible medir el caso en reposo.

- [x] EMA de RSQM como código muerto tras SIGNAL_WEAK → RESUELTO v0.57 (eliminados EMA + `ready` + τ; ver conversation_log 2026-08-07)
- [x] `tia_settle_min` depende de PRF (y otras también) → PROMOVIDO a tarea de análisis 2026-08-22.
      Analizado: el suelo fijo en tiempo es la forma correcta (TI §8.3.1.3: el margen es para
      LED+cable, no depende de PRF); lo que no tiene base física es el 10 %, que además es el que
      gobierna por debajo de ~2,4 kHz. Hallazgo mayor de paso: `setSampleRate` acepta hasta 5000 Hz
      pero desde ~2500 Hz los registros ALED se **invierten** (`ambient_margin` = 400 counts fijo,
      sin guard) y desde 2000 Hz la ventana de ambiente ya baja del mínimo de 50 µs de TI.
      Pendiente: decidir el techo de PRF soportado. Ver memoria
      `project_prf_range_settle_windows_task` y conversation_log 2026-08-22.
- [x] Cuando quito y pongo tensión a una placa, o doy al botón RESET ESP32, o cambio de placa UDP, los plots de pulsenest se vuelven locos al principio — RESUELTO 2026-09-15 (v1.50, spec §4.10): nada reseteaba los buffers al reiniciar el flujo; ahora un evento de discontinuidad (contador atrás, banner/RESET_REASON, cambio de fuente) los reinicia y avisa a las 10 ventanas

- Post-campaña: migrar `captures/` a v0.4 con un `tools/pulsenest_migrate.py` de una vez (sin `.pnraw`; plan v0.4 fase 6). Solo Alex ha usado las herramientas: sin retrocompatibilidad
- Post-campaña: retirar `session.json` a favor de la cabecera v0.4 cuando el formato lleve tiempo rodando
- Reloj: móvil (`ntp=1`) y portátil difieren 2,3 s (`offset_ms` en `reference_spo2.csv`). ¿Cuál va bien? Lo dice la foto de CLOCK ANCHOR. Para alinear placa y monitor basta la diferencia, ya medida por trama
- `pulsenest_convert.py`: comprobar también `reference_spo2.csv` byte a byte (hoy solo los CSV de placa)
- [ ] HR3: probar un pasa banda 0,5–15 Hz *zero-phase* de 4.º orden en lugar del paso bajo Butterworth 15 Hz
  actual. Primer paso: compararlos en la ventana HR3TEST (`HR3TestCalc`/`HR3TestWindow`) sobre capturas reales.
  Contexto (spec lib §HR3, v0.83): el pasa banda se descartó a propósito ("un corte alto cerca de la fundamental
  distorsiona lo que usa el HPS"); la media de la ventana quita el DC pero no la deriva lenta dentro de los 10 s,
  que es lo que podría ganar. A aclarar: el espectro de potencia no ve la fase, así que zero-phase solo aporta
  si importa la forma temporal; 0,5 Hz = 30 lpm es el suelo de PR OMS (atenúa ahí); zero-phase = filtfilt sobre
  la ventana (no causal); ¿4.º orden total, o 2.º aplicado ida y vuelta (magnitud al cuadrado)?
  (2026-10-01) El paso bajo antialias de HR3 ya es de 4.º orden en la lib v0.97. OJO: el espejo HR3TEST
  (`HR3TestCalc`) NO reproduce el firmware desde la v0.83 — sigue siendo un paso banda 2.º orden 0,4–15 Hz
  con controles BP low/high: rehacerlo es parte de esta tarea.
  (2026-10-01) MEDIDO en datos reales (SUBJ08 92 min + SUBJ09 30 min, réplica exacta del firmware):
  el paso alto 0,5 Hz (causal o zero-phase) EMPEORA HR3 — menos acuerdo con HR2 (−1,3 a −3 pts) y más
  picos < 72 lpm (6,7→9,3/11,3 % y 3,9→7,1/10,5 %), aunque sube el SQI. El detrend lineal = restar la media.
  Ver conversation_log 2026-10-01. Antes de seguir con esta tarea, revisar esa conclusión.

<!-- Triaged items land here briefly before removal, or are deleted outright. -->
