"""
Datos iniciales oficiales de Noticias Corporativas de Grupo Nouma.
Se insertan automáticamente en la primera ejecución si la tabla 'noticias' está vacía.
"""

INITIAL_NEWS = [
    {
        "slug": "certificacion-auditor-interno-iso-9001-2015",
        "titulo": "Curso de Formación y Certificación de Auditor Interno ISO 9001:2015",
        "resumen": "Dictada por Asistec Service YS, C.A., liderada por la Ing. Juditmilex Supelano, auditora certificada con amplia trayectoria en sistemas de gestión de la calidad.",
        "contenido": """<p>En <strong>Grupo Nouma</strong> creemos en nuestro talento humano y apostamos de manera continua por su crecimiento profesional y técnico. Por ello, se llevó a cabo la <strong>Formación en Auditores Internos para Sistemas de Gestión de la Calidad bajo la Normativa Internacional ISO 9001:2015</strong>, con una duración de 32 horas académicas dirigidas a integrantes claves y líderes departamentales de nuestra organización.</p>
<p>La finalidad de esta jornada intensiva fue proveer a los participantes de los conocimientos metodológicos y habilidades prácticas necesarias para planificar, organizar e implementar eficazmente un Sistema de Gestión de la Calidad fundamentado en estándares internacionales de excelencia industrial, así como ejecutar auditorías internas rigurosas para comprobar su mejora continua.</p>
<p>Esta capacitación especializada fue dictada por <strong>Asistec Service YS, C.A.</strong> y liderada por la <strong>Ing. Juditmilex Supelano</strong>, auditora certificada con destacada experiencia en el sector manufacturero y logístico nacional.</p>""",
        "categoria": "Calidad y Formación",
        "autor": "Grupo Nouma",
        "imagen_principal": "assets/images/news/auditores-iso-002.jpg",
        "destacada": 1,
        "estado": "publicado",
        "fecha_publicacion": "2024-06-18",
    },
    {
        "slug": "seguridad-manejo-sustancias-peligrosas-controladas",
        "titulo": "Curso de Seguridad en Manejo de Sustancias Peligrosas Controladas",
        "resumen": "De la mano de nuestros aliados en formación Tecum Asesoría Integral, el Lcdo. Manaure Peña guió a nuestro equipo operativo en prevención y respuesta segura.",
        "contenido": """<p>Continuando con el fortalecimiento técnico de nuestro talento y enfocados en garantizar operaciones seguras bajo la premisa de minimización de riesgos industriales, nuestro personal recibió la formación y certificación en <strong>Manejo de Sustancias Peligrosas Controladas</strong>, con una intensidad de 16 horas académicas.</p>
<h3>Prevención y Respuesta Oportuna</h3>
<p>El objetivo central del programa consistió en dotar a los colaboradores participantes de las herramientas técnicas y normativas para prevenir accidentes, incidentes y riesgos ambientales, así como aplicar protocolos de respuesta oportuna ante eventualidades vinculadas a sustancias, materias primas químicas y materiales controlados.</p>
<p>De la mano de nuestros aliados estratégicos en formación <strong>Tecum, Asesoría Integral</strong>, el <strong>Lcdo. Manaure Peña</strong> estuvo a cargo de guiar al equipo y compartir buenas prácticas esenciales para la cadena de almacenamiento, transporte y distribución de <strong>Grupo Nouma</strong>.</p>""",
        "categoria": "Seguridad Industrial",
        "autor": "Química Nouma",
        "imagen_principal": "assets/images/news/manejo-materiales-peligrosos.jpg",
        "destacada": 1,
        "estado": "publicado",
        "fecha_publicacion": "2024-05-25",
    },
    {
        "slug": "impacto-costo-fletes-asia-venezuela",
        "titulo": "Impacto en el Costo de Fletes Marítimos desde Asia hacia Venezuela",
        "resumen": "Análisis de las causas globales detrás del incremento en tarifas de transporte marítimo desde China y estrategias logísticas para mitigar su efecto en la industria nacional.",
        "contenido": """<p>El comercio internacional se ha visto impactado significativamente por las fluctuaciones en las tarifas del flete marítimo, especialmente en las rutas transpacíficas que conectan Asia con América Latina. Para el sector industrial venezolano, que mantiene un flujo relevante de abastecimiento de insumos desde China, este escenario exige planificación logística estratégica.</p>
<h3>¿A qué se debe este incremento?</h3>
<ul>
  <li><strong>Reajustes en cadenas globales de suministro:</strong> Las disrupciones logísticas recientes provocaron reacomodos de rutas, menor disponibilidad de contenedores vacíos en puertos de origen y picos de demanda estacional.</li>
  <li><strong>Variaciones en costos energéticos y operativos:</strong> Las oscilaciones en los precios de combustibles marítimos impactan de forma directa los recargos operativos de las líneas navieras.</li>
  <li><strong>Tensiones geopolíticas en rutas marítimas:</strong> La incertidumbre en pasos estratégicos internacionales ha elevado las primas de seguro y los tiempos de tránsito mundial.</li>
</ul>
<h3>Estrategias para mitigar el impacto en la importación</h3>
<ul>
  <li><strong>Diversificación inteligente de proveedores:</strong> Evaluar orígenes alternativos competitivos para materias primas críticas.</li>
  <li><strong>Consolidación y planificación anticipada de carga:</strong> Optimizar volúmenes de compra y programar embarques con aliados logísticos especializados como <strong>Nouma Trading &amp; Logistics</strong>.</li>
  <li><strong>Fortalecimiento de la producción local:</strong> Integrar insumos fabricados localmente con estándares de exportación para asegurar continuidad operativa.</li>
</ul>""",
        "categoria": "Comercio y Logística",
        "autor": "Nouma Trading & Logistics",
        "imagen_principal": "assets/images/news/buque-fletes-asia.jpeg",
        "destacada": 1,
        "estado": "publicado",
        "fecha_publicacion": "2024-06-15",
    },
    {
        "slug": "llegada-nuevas-materias-primas-industria-alimentaria",
        "titulo": "Llegada de Nuevas Materias Primas para la Industria Alimentaria",
        "resumen": "¡Atención sector alimentos! Incorporamos lotes de Maltodextrina, Lactato de Sodio, Polidextrosa y Ácido Ascórbico con alto rendimiento y despacho nacional.",
        "contenido": """<p>Nos complace anunciar al sector industrial alimentario venezolano la disponibilidad en nuestros almacenes de materias primas certificadas con excelente rendimiento tecnológico y precios altamente competitivos:</p>
<ul>
  <li><strong>Maltodextrina (Saco de 25 kg):</strong> Agente espesante, secante, estabilizante y vehículo portador ideal para formulaciones en polvo, ayudando además a prolongar la vida útil en alimentos envasados.</li>
  <li><strong>Lactato de Sodio (Carboya de 25 kg):</strong> Sal sódica del ácido láctico empleada ampliamente como regulador de acidez, humectante, emulsionante y conservante en productos cárnicos y procesados.</li>
  <li><strong>Polidextrosa (Saco de 25 kg):</strong> Ingrediente funcional versátil utilizado como sustituto parcial de azúcares y grasas, aportando fibra dietética, cuerpo y retención óptima de humedad.</li>
  <li><strong>Ácido Ascórbico / Vitamina C (Saco de 25 kg):</strong> Antioxidante y fortificante indispensable en jugos de frutas, bebidas, cereales, confitería, panificación y derivados.</li>
</ul>
<p>En <strong>Química Nouma</strong> garantizamos almacenamiento seguro y despacho oportuno a todo el territorio nacional desde nuestro centro logístico en Valencia, Estado Carabobo.</p>""",
        "categoria": "Suministros Químicos",
        "autor": "Química Nouma",
        "imagen_principal": "assets/images/news/materias-primas-alimentos.jpeg",
        "destacada": 0,
        "estado": "publicado",
        "fecha_publicacion": "2024-06-19",
    },
    {
        "slug": "desarrollo-nuevos-productos-refrigerante-vencatalyst",
        "titulo": "Desarrollo de Nuevos Productos: Refrigerante 50-50 y Cera Industrial",
        "resumen": "Vencatalyst presenta su nueva línea de Refrigerante 50-50 multipropósito de tercera y cuarta generación y concentrado emulsionable autobrillante para alto tráfico.",
        "contenido": """<p>Especializada en la formulación y manufactura de especialidades químicas de alto rendimiento en Venezuela, nuestra filial <strong>Vencatalyst</strong> presenta dos soluciones formuladas bajo rigurosos controles de calidad industrial:</p>
<h3>1. Refrigerante 50-50 Multipropósito de Alto Desempeño</h3>
<p>Desarrollado con tecnología de tercera y cuarta generación para vehículos livianos y transporte de carga ligera:</p>
<ul>
  <li>Diseñado para inhibir eficazmente la corrosión, cavitación, formación de espuma y proliferación de agentes biológicos.</li>
  <li>Brinda protección prolongada mediante reserva alcalina balanceada.</li>
  <li>Optimiza la transferencia térmica, mejorando la eficiencia y vida útil del motor.</li>
  <li>Previene incrustaciones y herrumbre en radiadores, bombas y aleaciones metálicas especiales.</li>
</ul>
<h3>2. Concentrado de Cera para Pisos Emulsionable y Autobrillante</h3>
<ul>
  <li>Alta rentabilidad comercial e industrial: formulado para dilución con agua en relación 5 a 1.</li>
  <li>Forma una película protectora de alta resistencia para superficies sometidas a tráfico intenso.</li>
  <li>Restaura y realza el brillo en pisos expuestos a condiciones exigentes.</li>
  <li>Incorpora aditivos antiestáticos para un acabado uniforme y pulido sin abrasión.</li>
</ul>""",
        "categoria": "Innovación Industrial",
        "autor": "Vencatalyst",
        "imagen_principal": "assets/images/news/desarrollo-aceite-refrigerante.jpg",
        "destacada": 0,
        "estado": "publicado",
        "fecha_publicacion": "2024-06-20",
    },
]
