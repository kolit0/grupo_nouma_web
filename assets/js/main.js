/**
 * Grupo Nouma - Motor Frontend Corporativo (ES6+)
 * Conecta con la API Python WSGI (/api) en CloudLinux Passenger de cPanel.
 */

const NOUMA_API = {
  baseUrl: './api',

  async getNoticias(params = {}) {
    const qs = new URLSearchParams(params).toString();
    const endpoint = `${this.baseUrl}/noticias${qs ? `?${qs}` : ''}`;
    try {
      const res = await fetch(endpoint, { headers: { Accept: 'application/json' } });
      if (res.ok) {
        const data = await res.json();
        if (data && Array.isArray(data.noticias)) {
          return data.noticias;
        }
      }
    } catch (_) {
      // Respaldo instantáneo al snapshot JSON sincronizado por Python
    }

    const fallbackRes = await fetch(`${this.baseUrl}/noticias_fallback.json`, { cache: 'no-cache' });
    if (!fallbackRes.ok) return [];
    const fallbackData = await fallbackRes.json();
    let list = Array.isArray(fallbackData.noticias) ? fallbackData.noticias : [];

    if (params.categoria) {
      list = list.filter((n) => n.categoria === params.categoria);
    }
    if (params.q) {
      const term = params.q.toLowerCase();
      list = list.filter(
        (n) =>
          (n.titulo || '').toLowerCase().includes(term) ||
          (n.resumen || '').toLowerCase().includes(term) ||
          (n.contenido || '').toLowerCase().includes(term)
      );
    }
    if (params.limit) {
      list = list.slice(0, Number(params.limit));
    }
    return list;
  },

  async getDetalleNoticia(slugOrId) {
    try {
      const res = await fetch(`${this.baseUrl}/noticias/${encodeURIComponent(slugOrId)}`, {
        headers: { Accept: 'application/json' },
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.noticia) return data;
      }
    } catch (_) {
      // Respaldo desde snapshot local
    }

    const all = await this.getNoticias({ limit: 100 });
    const found = all.find((n) => String(n.id) === String(slugOrId) || n.slug === slugOrId);
    if (!found) return null;
    const relacionadas = all.filter((n) => n.id !== found.id).slice(0, 3);
    return { noticia: found, relacionadas };
  },

  async enviarContacto(payload) {
    const res = await fetch(`${this.baseUrl}/contacto`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.message || 'No se pudo procesar la solicitud en este momento.');
    }
    return data;
  },
};

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatFechaEs(isoDate) {
  if (!isoDate) return '';
  const parts = String(isoDate).split('T')[0].split('-');
  if (parts.length !== 3) return isoDate;
  const meses = [
    'Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun',
    'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic',
  ];
  const m = parseInt(parts[1], 10) - 1;
  return `${parseInt(parts[2], 10)} ${meses[m] || parts[1]} ${parts[0]}`;
}

const SANITIZE_ALLOWED_ELEMENTS = [
  'p', 'h2', 'h3', 'h4', 'strong', 'em', 'b', 'i', 'ul', 'ol', 'li', 'br', 'blockquote', 'a',
];
const SANITIZE_ALLOWED_ATTRIBUTES = ['class', 'href', 'target', 'rel'];

let domPurifyPromise = null;

function loadDOMPurify() {
  if (!domPurifyPromise) {
    domPurifyPromise = import('https://cdn.jsdelivr.net/npm/dompurify@3.2.4/+esm')
      .then((mod) => mod.default ?? mod)
      .catch((err) => {
        domPurifyPromise = null;
        throw err;
      });
  }
  return domPurifyPromise;
}

function sanitizeWithDOMParser(html) {
  const parser = new DOMParser();
  const doc = parser.parseFromString(String(html ?? ''), 'text/html');
  const allowedTagSet = new Set(SANITIZE_ALLOWED_ELEMENTS.map((tag) => tag.toUpperCase()));
  const allowedAttrSet = new Set(SANITIZE_ALLOWED_ATTRIBUTES.map((attr) => attr.toLowerCase()));
  const fragment = document.createDocumentFragment();

  const sanitizeNode = (sourceNode) => {
    if (sourceNode.nodeType === Node.TEXT_NODE) {
      return document.createTextNode(sourceNode.textContent || '');
    }
    if (sourceNode.nodeType !== Node.ELEMENT_NODE) {
      return null;
    }
    const tag = sourceNode.tagName.toUpperCase();
    if (!allowedTagSet.has(tag)) {
      return null;
    }
    const cleanEl = document.createElement(sourceNode.tagName.toLowerCase());
    Array.from(sourceNode.attributes).forEach((attr) => {
      const name = attr.name.toLowerCase();
      if (!allowedAttrSet.has(name)) return;
      if (name === 'href') {
        const normalized = attr.value.trim().replace(/[\u0000-\u0020]+/g, '').toLowerCase();
        if (
          normalized.startsWith('javascript:') ||
          normalized.startsWith('data:') ||
          normalized.startsWith('vbscript:')
        ) {
          return;
        }
      }
      cleanEl.setAttribute(name, attr.value);
    });
    if (tag === 'A' && cleanEl.getAttribute('target') === '_blank') {
      cleanEl.setAttribute('rel', 'noopener noreferrer');
    }
    Array.from(sourceNode.childNodes).forEach((child) => {
      const cleanChild = sanitizeNode(child);
      if (cleanChild) cleanEl.appendChild(cleanChild);
    });
    return cleanEl;
  };

  Array.from(doc.body.childNodes).forEach((child) => {
    const cleanChild = sanitizeNode(child);
    if (cleanChild) fragment.appendChild(cleanChild);
  });
  return fragment;
}

async function safeSetHTML(el, html) {
  if (!el) return;
  const rawHtml = String(html ?? '');

  if ('setHTML' in Element.prototype) {
    el.setHTML(rawHtml, {
      sanitizer: {
        elements: SANITIZE_ALLOWED_ELEMENTS,
        attributes: SANITIZE_ALLOWED_ATTRIBUTES,
      },
    });
    return;
  }

  try {
    const DOMPurify = await loadDOMPurify();
    el.innerHTML = DOMPurify.sanitize(rawHtml, {
      ALLOWED_TAGS: [...SANITIZE_ALLOWED_ELEMENTS, '#text'],
      ALLOWED_ATTR: SANITIZE_ALLOWED_ATTRIBUTES,
      ALLOW_ARIA_ATTR: false,
      ALLOW_DATA_ATTR: false,
      KEEP_CONTENT: false,
    });
  } catch (_) {
    el.replaceChildren(sanitizeWithDOMParser(rawHtml));
  }
}

document.addEventListener(
  'error',
  (e) => {
    const target = e.target;
    if (target && target.tagName === 'IMG' && target.dataset.fallbackSrc && !target.dataset.fallbackApplied) {
      target.dataset.fallbackApplied = '1';
      target.src = target.dataset.fallbackSrc;
    }
  },
  true
);

function renderNewsCard(item) {
  const slug = encodeURIComponent(item.slug || item.id);
  const imgSrc = escapeHtml(item.imagen_principal || 'assets/images/brand/logo-grupo-nouma.jpeg');
  const titulo = escapeHtml(item.titulo);
  const resumen = escapeHtml(item.resumen);
  const categoria = escapeHtml(item.categoria || 'Corporativo');
  const autor = escapeHtml(item.autor || 'Grupo Nouma');
  const fecha = escapeHtml(formatFechaEs(item.fecha_publicacion));

  return `
    <article class="company-card bg-white rounded-2xl border border-slate-200/80 overflow-hidden flex flex-col h-full shadow-sm">
      <a href="./News.html?slug=${slug}" class="relative block h-52 overflow-hidden bg-slate-100">
        <img src="./${imgSrc}" alt="${titulo}" width="800" height="450" loading="lazy"
             data-fallback-src="./assets/images/brand/logo-grupo-nouma.jpeg"
             class="company-card-img w-full h-full object-cover" />
        <span class="absolute top-3.5 left-3.5 bg-slate-900/85 backdrop-blur-sm text-sky-300 text-xs font-semibold px-3 py-1 rounded-full border border-sky-400/20">
          ${categoria}
        </span>
      </a>
      <div class="p-6 flex flex-col flex-grow">
        <div class="flex items-center gap-2 text-xs text-slate-500 mb-2.5">
          <span>${fecha}</span>
          <span>•</span>
          <span class="font-medium text-slate-600">${autor}</span>
        </div>
        <h3 class="text-lg font-bold text-slate-900 leading-snug mb-2.5 line-clamp-2 hover:text-sky-700 transition-colors">
          <a href="./News.html?slug=${slug}">${titulo}</a>
        </h3>
        <p class="text-sm text-slate-600 leading-relaxed mb-5 line-clamp-3 flex-grow">
          ${resumen}
        </p>
        <div class="pt-4 border-t border-slate-100 mt-auto">
          <a href="./News.html?slug=${slug}"
             class="inline-flex items-center gap-1.5 text-sm font-semibold text-sky-700 hover:text-sky-900 transition-colors group">
            <span>Leer publicación completa</span>
            <svg aria-hidden="true" class="w-4 h-4 transform group-hover:translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3"></path>
            </svg>
          </a>
        </div>
      </div>
    </article>
  `;
}

/* ==========================================================================
   Inicialización de Navegación, Animaciones, Formularios y Noticias
   ========================================================================== */
document.addEventListener('DOMContentLoaded', () => {
  // 1. Header pegajoso y menú móvil
  const navbar = document.getElementById('main-navbar');
  const mobileBtn = document.getElementById('mobile-menu-btn');
  const mobileDrawer = document.getElementById('mobile-menu-drawer');

  if (navbar) {
    const onScroll = () => {
      if (window.scrollY > 24) {
        navbar.classList.add('scrolled');
      } else {
        navbar.classList.remove('scrolled');
      }
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  if (mobileBtn && mobileDrawer) {
    const closeMobileDrawer = (returnFocus = false) => {
      if (mobileDrawer.classList.contains('hidden')) return;
      mobileDrawer.classList.add('hidden');
      mobileBtn.setAttribute('aria-expanded', 'false');
      if (returnFocus) mobileBtn.focus();
    };

    mobileBtn.addEventListener('click', () => {
      const expanded = mobileBtn.getAttribute('aria-expanded') === 'true';
      mobileBtn.setAttribute('aria-expanded', String(!expanded));
      mobileDrawer.classList.toggle('hidden');
    });

    mobileDrawer.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => closeMobileDrawer(false));
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !mobileDrawer.classList.contains('hidden')) {
        closeMobileDrawer(true);
      }
    });
  }

  // 1.1 Indicador Deslizante Fluido para el Nav Bar + ScrollSpy Moderno
  const desktopNav = document.getElementById('desktop-nav');
  const floatingPill = document.getElementById('nav-floating-pill');
  if (desktopNav && floatingPill) {
    const navLinks = Array.from(desktopNav.querySelectorAll('.nav-link-box'));
    const supportsScrollTargetGroup =
      typeof CSS !== 'undefined' && CSS.supports && CSS.supports('scroll-target-group: auto');

    const movePillTo = (target) => {
      if (!target) return;
      const linkRect = target.getBoundingClientRect();
      const navRect = desktopNav.getBoundingClientRect();

      floatingPill.style.width = `${linkRect.width}px`;
      floatingPill.style.height = `${linkRect.height}px`;
      floatingPill.style.setProperty('--pill-x', `${linkRect.left - navRect.left}px`);
      floatingPill.style.setProperty('--pill-y', `${linkRect.top - navRect.top}px`);
      floatingPill.style.opacity = '1';
      floatingPill.style.scale = '1';
    };

    const inicioEl = document.getElementById('Inicio');
    const spyTargets = [
      {
        el:
          inicioEl && inicioEl !== document.body
            ? inicioEl
            : document.querySelector('.hero-industrial-bg'),
        id: 'Inicio',
      },
      { el: document.getElementById('Empresas'), id: 'Empresas' },
      { el: document.getElementById('Valores'), id: 'Valores' },
      { el: document.getElementById('Soluciones'), id: 'Soluciones' },
      {
        el: document.getElementById('Contactanos') || document.getElementById('TrabajaNosotros'),
        id: 'TrabajaNosotros',
      },
    ].filter((item) => item.el);

    const getActiveNavLink = () => {
      if (spyTargets.length > 0 && supportsScrollTargetGroup) {
        const nativeCurrent = desktopNav.querySelector('a:target-current');
        if (nativeCurrent) return nativeCurrent;
        if (window.scrollY < 100 && !window.location.hash) {
          return desktopNav.querySelector('a[href="#Inicio"]');
        }
      }
      return desktopNav.querySelector(
        '.nav-link-box.target-current, .nav-link-box.active, .nav-link-box[aria-current="true"], .nav-link-box[aria-current="page"]'
      );
    };

    const resetPill = () => {
      const activeLink = getActiveNavLink();
      if (activeLink) {
        movePillTo(activeLink);
      } else {
        floatingPill.style.opacity = '0';
        floatingPill.style.scale = '0.95';
      }
    };

    navLinks.forEach((link) => {
      link.addEventListener('mouseenter', () => movePillTo(link));
      link.addEventListener('focus', () => movePillTo(link));
    });

    desktopNav.addEventListener('mouseleave', resetPill);
    desktopNav.addEventListener('blur', resetPill, true);

    if (spyTargets.length > 0) {
      const isMatchingNavLink = (link, id) => {
        const href = link.getAttribute('href') || '';
        return (
          href === `#${id}` ||
          href.endsWith(`#${id}`) ||
          (id === 'Valores' && href.endsWith('#ElGrupo'))
        );
      };

      if (supportsScrollTargetGroup) {
        const syncScrollSpy = () => {
          const currentLink =
            desktopNav.querySelector('a:target-current') ||
            (window.scrollY < 100 && !window.location.hash
              ? desktopNav.querySelector('a[href="#Inicio"]')
              : null);
          navLinks.forEach((link) => {
            link.setAttribute('aria-current', link === currentLink ? 'true' : 'false');
          });
          if (currentLink && !desktopNav.matches(':hover')) {
            movePillTo(currentLink);
          }
        };

        syncScrollSpy();
        document.addEventListener('scrollend', syncScrollSpy);
        window.addEventListener('hashchange', syncScrollSpy);
      } else if ('IntersectionObserver' in window) {
        const targetIdMap = new Map(spyTargets.map((item) => [item.el, item.id]));
        const setActiveSpyId = (id) => {
          let activeLink = null;
          navLinks.forEach((link) => {
            const isActive = isMatchingNavLink(link, id);
            link.classList.toggle('target-current', isActive);
            link.setAttribute('aria-current', isActive ? 'true' : 'false');
            if (isActive) activeLink = link;
          });
          if (activeLink && !desktopNav.matches(':hover')) {
            movePillTo(activeLink);
          }
        };

        const spyObserver = new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              if (entry.isIntersecting) {
                const matchedId = targetIdMap.get(entry.target);
                if (matchedId) setActiveSpyId(matchedId);
              }
            });
          },
          { rootMargin: '-50% 0px -50% 0px', threshold: 0 }
        );

        spyTargets.forEach((item) => spyObserver.observe(item.el));
        if (window.scrollY < 100 && !window.location.hash) {
          setActiveSpyId('Inicio');
        }
      }
    }

    // Posicionamiento inicial al cargar
    setTimeout(resetPill, 100);
    window.addEventListener('resize', resetPill);
  }

  // 1.2 Showcase Moderno de Empresas (Transición Dimensional Framer Motion)
  const companySlides = document.querySelectorAll('.company-showcase-slide');
  const companyTabBtns = document.querySelectorAll('.company-tab-btn');
  const companyTabPill = document.getElementById('company-tabs-pill');
  const companyTabsContainer = document.getElementById('company-carousel-tabs');
  const companyDots = document.querySelectorAll('.company-dot-btn');
  const companyProgressBar = document.getElementById('company-carousel-progress');
  const companyPauseBtn = document.getElementById('company-carousel-pause-btn');
  const showcaseContainer = document.getElementById('company-carousel-viewport');
  const empresasSection = document.getElementById('Empresas');

  if (companySlides.length > 0) {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let companyCurrentIndex = 0;
    let autoInterval = null;
    let progressRafId = null;
    let isVisibleOnScreen = true;
    let isHovering = false;
    let isPaused = prefersReducedMotion.matches;
    const SHOWCASE_DURATION = 7500;

    function updatePauseButton() {
      if (!companyPauseBtn) return;
      companyPauseBtn.textContent = isPaused ? 'Reanudar rotación' : 'Pausar rotación';
    }

    function updateCompanyTabPill(index) {
      if (!companyTabPill || !companyTabsContainer || !companyTabBtns[index]) return;
      const activeBtn = companyTabBtns[index];
      const containerRect = companyTabsContainer.getBoundingClientRect();
      const btnRect = activeBtn.getBoundingClientRect();

      companyTabPill.style.width = `${btnRect.width}px`;
      companyTabPill.style.setProperty(
        '--tab-pill-x',
        `${btnRect.left - containerRect.left + companyTabsContainer.scrollLeft}px`
      );
    }

    function resetProgressBar() {
      if (!companyProgressBar) return;
      if (progressRafId) {
        cancelAnimationFrame(progressRafId);
        progressRafId = null;
      }
      companyProgressBar.style.transition = 'none';
      companyProgressBar.style.transformOrigin = 'left center';
      companyProgressBar.style.transform = 'scaleX(0)';
    }

    function triggerProgressBar() {
      if (!companyProgressBar) return;
      resetProgressBar();
      if (isPaused || prefersReducedMotion.matches) return;
      progressRafId = requestAnimationFrame(() => {
        progressRafId = requestAnimationFrame(() => {
          companyProgressBar.style.transition = `transform ${SHOWCASE_DURATION}ms linear`;
          companyProgressBar.style.transform = 'scaleX(1)';
          progressRafId = null;
        });
      });
    }

    function stopAutoLoop() {
      if (autoInterval) {
        clearInterval(autoInterval);
        autoInterval = null;
      }
      resetProgressBar();
    }

    function startAutoLoop() {
      stopAutoLoop();
      if (isPaused || prefersReducedMotion.matches) return;
      triggerProgressBar();

      autoInterval = setInterval(() => {
        if (isPaused || prefersReducedMotion.matches) return;
        const actuallyHovering = showcaseContainer && showcaseContainer.matches(':hover');
        if (isVisibleOnScreen && !actuallyHovering && !isHovering) {
          goToCompanySlide(companyCurrentIndex + 1, false);
          triggerProgressBar();
        }
      }, SHOWCASE_DURATION);
    }

    function goToCompanySlide(index, restartTimer = true) {
      if (index < 0) index = companySlides.length - 1;
      if (index >= companySlides.length) index = 0;
      companyCurrentIndex = index;

      companySlides.forEach((slide, idx) => {
        slide.classList.toggle('is-active', idx === companyCurrentIndex);
      });

      companyTabBtns.forEach((btn, idx) => {
        const isCurrent = idx === companyCurrentIndex;
        btn.setAttribute('aria-selected', String(isCurrent));
        btn.setAttribute('tabindex', isCurrent ? '0' : '-1');
        if (isCurrent) {
          btn.classList.add('text-white');
          btn.classList.remove('text-slate-600', 'hover:text-slate-900');
        } else {
          btn.classList.remove('text-white');
          btn.classList.add('text-slate-600', 'hover:text-slate-900');
        }
      });
      updateCompanyTabPill(companyCurrentIndex);

      companyDots.forEach((dot, idx) => {
        const isCurrent = idx === companyCurrentIndex;
        dot.setAttribute('aria-current', String(isCurrent));
        if (isCurrent) {
          dot.classList.add('bg-sky-600', 'w-8');
          dot.classList.remove('bg-slate-300', 'w-2.5');
        } else {
          dot.classList.remove('bg-sky-600', 'w-8');
          dot.classList.add('bg-slate-300', 'w-2.5');
        }
      });

      if (restartTimer && !isPaused && !prefersReducedMotion.matches) {
        startAutoLoop();
      }
    }

    updatePauseButton();
    if (companyPauseBtn) {
      companyPauseBtn.addEventListener('click', () => {
        isPaused = !isPaused;
        updatePauseButton();
        if (isPaused) {
          stopAutoLoop();
        } else {
          startAutoLoop();
        }
      });
    }

    prefersReducedMotion.addEventListener?.('change', (e) => {
      isPaused = e.matches;
      updatePauseButton();
      if (isPaused) {
        stopAutoLoop();
      } else if (isVisibleOnScreen) {
        startAutoLoop();
      }
    });

    // Detección de visibilidad en pantalla con IntersectionObserver
    if ('IntersectionObserver' in window && empresasSection) {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            isVisibleOnScreen = entry.isIntersecting;
            if (isVisibleOnScreen && !autoInterval && !isPaused && !prefersReducedMotion.matches) {
              startAutoLoop();
            } else if (!isVisibleOnScreen) {
              stopAutoLoop();
            }
          });
        },
        { threshold: 0.15 }
      );
      observer.observe(empresasSection);
    } else if (!isPaused) {
      startAutoLoop();
    }

    // Eventos de Pestañas: click y navegación por teclado en el tablist
    companyTabBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const slideIdx = parseInt(btn.getAttribute('data-company-slide'), 10);
        goToCompanySlide(slideIdx);
      });
    });

    if (companyTabsContainer) {
      companyTabsContainer.addEventListener('keydown', (e) => {
        const tabs = Array.from(companyTabBtns);
        const currentIdx = tabs.indexOf(document.activeElement);
        if (currentIdx === -1) return;

        let nextIdx = null;
        if (e.key === 'ArrowRight') {
          nextIdx = (currentIdx + 1) % tabs.length;
        } else if (e.key === 'ArrowLeft') {
          nextIdx = (currentIdx - 1 + tabs.length) % tabs.length;
        } else if (e.key === 'Home') {
          nextIdx = 0;
        } else if (e.key === 'End') {
          nextIdx = tabs.length - 1;
        }

        if (nextIdx !== null) {
          e.preventDefault();
          goToCompanySlide(nextIdx);
          tabs[nextIdx].focus();
        }
      });
    }

    // Puntos de Navegación
    companyDots.forEach((dot) => {
      dot.addEventListener('click', () => {
        const slideIdx = parseInt(dot.getAttribute('data-dot-slide'), 10);
        goToCompanySlide(slideIdx);
      });
    });

    // Botones de Navegación Anterior / Siguiente
    document.querySelectorAll('.carousel-nav-btn.prev-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        goToCompanySlide(companyCurrentIndex - 1);
      });
    });

    document.querySelectorAll('.carousel-nav-btn.next-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        goToCompanySlide(companyCurrentIndex + 1);
      });
    });

    // Control de hover no bloqueante
    if (showcaseContainer) {
      showcaseContainer.addEventListener('mouseenter', () => {
        isHovering = true;
        resetProgressBar();
      });
      showcaseContainer.addEventListener('mouseleave', () => {
        isHovering = false;
        if (!isPaused && !prefersReducedMotion.matches && isVisibleOnScreen) {
          startAutoLoop();
        }
      });
    }

    // Soporte para gestos táctiles en móviles
    let touchStartX = 0;
    let touchEndX = 0;
    if (showcaseContainer) {
      showcaseContainer.addEventListener(
        'touchstart',
        (e) => {
          touchStartX = e.changedTouches[0].screenX;
        },
        { passive: true }
      );

      showcaseContainer.addEventListener(
        'touchend',
        (e) => {
          touchEndX = e.changedTouches[0].screenX;
          const diff = touchStartX - touchEndX;
          if (Math.abs(diff) > 40) {
            if (diff > 0) {
              goToCompanySlide(companyCurrentIndex + 1);
            } else {
              goToCompanySlide(companyCurrentIndex - 1);
            }
          }
        },
        { passive: true }
      );
    }

    // Inicializar primera diapositiva y posicionar pill
    setTimeout(() => {
      goToCompanySlide(0, !isPaused && !prefersReducedMotion.matches);
    }, 120);

    window.addEventListener('resize', () => {
      updateCompanyTabPill(companyCurrentIndex);
    });
  }

  // 2. Animaciones de aparición progresiva
  const revealEls = document.querySelectorAll('[data-reveal]');
  if ('IntersectionObserver' in window && revealEls.length > 0) {
    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('revealed');
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.1 }
    );
    revealEls.forEach((el) => obs.observe(el));
  } else {
    revealEls.forEach((el) => el.classList.add('revealed'));
  }

  // 3. Carga de noticias destacadas en index.html
  const homeNewsGrid = document.getElementById('home-news-grid');
  if (homeNewsGrid) {
    NOUMA_API.getNoticias({ limit: 3 })
      .then((items) => {
        if (!items.length) {
          homeNewsGrid.innerHTML = `
            <div class="col-span-full text-center py-12 text-slate-500">
              No hay publicaciones disponibles en este momento.
            </div>`;
          return;
        }
        homeNewsGrid.innerHTML = items.map(renderNewsCard).join('');
      })
      .catch(() => {
        homeNewsGrid.innerHTML = `
          <div class="col-span-full text-center py-12 text-slate-500">
            Visite nuestra <a href="./News.html" class="text-sky-600 underline">Sala de Prensa</a> para ver todas las noticias.
          </div>`;
      });
  }

  // 4. Selector de pestañas del formulario (Comercial vs Talento Humano)
  const tabBtns = document.querySelectorAll('[data-contact-tab]');
  const tipoInput = document.getElementById('contact_tipo');
  const areaSelect = document.getElementById('contact_area');
  const empresaWrapper = document.getElementById('empresa_field_wrapper');
  const formHeading = document.getElementById('contact_form_heading');
  const formSub = document.getElementById('contact_form_subtitle');

  const opcionesComercial = [
    'Química Nouma - Cotización de Materias Primas',
    'Nouma Trading & Logistics - Importación / Exportación',
    'Vencatalyst - Especialidades Químicas Industriales',
  ];

  const opcionesTalento = [
    'Logística, Almacén y Distribución',
    'Operaciones Químicas y Control de Calidad',
    'Ventas Técnicas y Comercialización',
    'Comercio Exterior y Aduanas',
    'Administración, Finanzas y RRHH',
    'Servicios Generales y Seguridad Industrial',
  ];

  function activarModoFormulario(modo) {
    if (!tipoInput || !areaSelect) return;
    tipoInput.value = modo;

    tabBtns.forEach((btn) => {
      const active = btn.getAttribute('data-contact-tab') === modo;
      btn.setAttribute('aria-selected', String(active));
      btn.setAttribute('tabindex', active ? '0' : '-1');
      btn.className = active
        ? 'flex-1 py-2.5 px-4 rounded-xl text-sm font-semibold bg-sky-600 text-white shadow-sm transition-all'
        : 'flex-1 py-2.5 px-4 rounded-xl text-sm font-semibold text-slate-600 hover:text-slate-900 transition-all';
    });

    const lista = modo === 'talento' ? opcionesTalento : opcionesComercial;
    areaSelect.innerHTML = lista
      .map((op) => `<option value="${escapeHtml(op)}">${escapeHtml(op)}</option>`)
      .join('');

    if (empresaWrapper) {
      empresaWrapper.style.display = modo === 'talento' ? 'none' : 'block';
    }
    if (formHeading) {
      formHeading.textContent =
        modo === 'talento' ? 'Postúlate a Nuestro Equipo' : 'Solicitar Cotización o Asesoría';
    }
    if (formSub) {
      formSub.textContent =
        modo === 'talento'
          ? 'Déjanos tus datos profesionales y área de especialidad para procesos de selección en Grupo Nouma.'
          : 'Nuestro equipo técnico y logístico responderá tu requerimiento con atención personalizada.';
    }
  }

  tabBtns.forEach((btn) => {
    btn.addEventListener('click', () => activarModoFormulario(btn.getAttribute('data-contact-tab')));
  });

  const contactTablist = tabBtns[0]?.closest('[role="tablist"]');
  if (contactTablist) {
    contactTablist.addEventListener('keydown', (e) => {
      const tabs = Array.from(tabBtns);
      const currentIdx = tabs.indexOf(document.activeElement);
      if (currentIdx === -1) return;
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        e.preventDefault();
        const nextIdx =
          e.key === 'ArrowRight'
            ? (currentIdx + 1) % tabs.length
            : (currentIdx - 1 + tabs.length) % tabs.length;
        const nextTab = tabs[nextIdx];
        activarModoFormulario(nextTab.getAttribute('data-contact-tab'));
        nextTab.focus();
      }
    });
  }

  // Si el usuario hace clic en enlaces hacia #TrabajaNosotros, activar automáticamente la pestaña Talento
  document.querySelectorAll('a[href="#TrabajaNosotros"]').forEach((link) => {
    link.addEventListener('click', () => activarModoFormulario('talento'));
  });

  // 5. Validación accesible y envío asíncrono seguro del formulario hacia la API Python
  const contactForm = document.getElementById('nouma-contact-form');
  const feedbackBox = document.getElementById('contact-feedback');
  const submitBtn = document.getElementById('contact-submit-btn');

  if (contactForm) {
    const requiredFieldIds = ['contact_nombre', 'contact_email', 'contact_telefono', 'contact_mensaje'];
    const requiredFields = requiredFieldIds
      .map((id) => document.getElementById(id))
      .filter(Boolean);

    const getFieldErrorMessage = (field) => {
      field.setCustomValidity('');
      const trimmed = field.value.trim();
      if (field.hasAttribute('required') && !trimmed) {
        field.setCustomValidity('Este campo es obligatorio.');
      }
      if (field.validity.valid) return '';
      if (field.validity.valueMissing || !trimmed) {
        return 'Este campo es obligatorio.';
      }
      if (field.validity.typeMismatch && field.type === 'email') {
        return 'Ingresa un correo electrónico válido (ej. nombre@empresa.com).';
      }
      if (field.validity.tooLong) {
        return `Máximo ${field.maxLength} caracteres permitidos.`;
      }
      return field.validationMessage || 'Por favor verifica este campo.';
    };

    const setFieldError = (field, message) => {
      const errorEl = document.getElementById(`error-${field.id}`);
      if (message) {
        field.setAttribute('aria-invalid', 'true');
        field.classList.add('border-rose-500', 'focus:ring-rose-500', 'focus:border-rose-500');
        field.classList.remove('border-slate-300', 'focus:ring-sky-500', 'focus:border-sky-500');
        if (errorEl) {
          errorEl.textContent = message;
          errorEl.classList.remove('hidden');
        }
      } else {
        field.removeAttribute('aria-invalid');
        field.classList.remove('border-rose-500', 'focus:ring-rose-500', 'focus:border-rose-500');
        field.classList.add('border-slate-300', 'focus:ring-sky-500', 'focus:border-sky-500');
        if (errorEl) {
          errorEl.textContent = '';
          errorEl.classList.add('hidden');
        }
      }
    };

    const validateField = (field) => {
      const message = getFieldErrorMessage(field);
      setFieldError(field, message);
      return !message;
    };

    requiredFields.forEach((field) => {
      field.addEventListener('input', () => {
        field.dataset.edited = '1';
        field.setCustomValidity('');
        if (field.getAttribute('aria-invalid') === 'true' && getFieldErrorMessage(field) === '') {
          setFieldError(field, '');
        }
      });

      field.addEventListener('blur', () => {
        if (field.dataset.edited === '1' || field.getAttribute('aria-invalid') === 'true') {
          validateField(field);
        }
      });
    });

    contactForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!submitBtn || !feedbackBox) return;

      let firstInvalidField = null;
      requiredFields.forEach((field) => {
        const isValid = validateField(field);
        if (!isValid && !firstInvalidField) {
          firstInvalidField = field;
        }
      });

      if (firstInvalidField) {
        firstInvalidField.focus();
        return;
      }

      const originalText = submitBtn.innerHTML;
      submitBtn.disabled = true;
      submitBtn.innerHTML = '<span>Enviando solicitud...</span>';
      feedbackBox.className = 'hidden';

      const payload = {
        tipo: document.getElementById('contact_tipo')?.value || 'comercial',
        nombre: document.getElementById('contact_nombre')?.value.trim() || '',
        empresa: document.getElementById('contact_empresa')?.value.trim() || '',
        email: document.getElementById('contact_email')?.value.trim() || '',
        telefono: document.getElementById('contact_telefono')?.value.trim() || '',
        area_interes: document.getElementById('contact_area')?.value || '',
        mensaje: document.getElementById('contact_mensaje')?.value.trim() || '',
        website_url: document.getElementById('contact_website_hp')?.value || '',
      };

      try {
        const res = await NOUMA_API.enviarContacto(payload);
        feedbackBox.className =
          'p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium mb-4';
        feedbackBox.textContent =
          res.message || '¡Solicitud enviada con éxito! Nos comunicaremos con usted a la brevedad.';
        contactForm.reset();
        requiredFields.forEach((field) => {
          delete field.dataset.edited;
          field.setCustomValidity('');
          setFieldError(field, '');
        });
        activarModoFormulario(payload.tipo);
      } catch (err) {
        feedbackBox.className =
          'p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm mb-4';
        feedbackBox.innerHTML = `<strong>Aviso:</strong> ${escapeHtml(
          err.message
        )} También puede escribirnos directamente a <a href="mailto:info@gruponouma.com" class="underline font-semibold">info@gruponouma.com</a>.`;
      } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = originalText;
      }
    });
  }

  // 6. Lógica completa de Sala de Prensa y Lector Dinámico (News.html)
  const newsPageRoot = document.getElementById('news-page-root');
  if (newsPageRoot) {
    initNewsCenter();
  }
});

async function initNewsCenter() {
  const urlParams = new URLSearchParams(window.location.search);
  const slugParam = urlParams.get('slug') || urlParams.get('id');

  const listSection = document.getElementById('news-list-view');
  const detailSection = document.getElementById('news-detail-view');
  const gridContainer = document.getElementById('news-full-grid');
  const searchInput = document.getElementById('news-search-input');
  const categoryBar = document.getElementById('news-category-pills');

  if (slugParam && detailSection && listSection) {
    listSection.classList.add('hidden');
    detailSection.classList.remove('hidden');

    const detailData = await NOUMA_API.getDetalleNoticia(slugParam);
    const articleContainer = document.getElementById('news-article-container');
    const relatedGrid = document.getElementById('news-related-grid');

    if (!detailData || !detailData.noticia) {
      articleContainer.innerHTML = `
        <div class="text-center py-16">
          <h2 class="text-2xl font-bold text-slate-900 mb-3">Publicación no encontrada</h2>
          <p class="text-slate-600 mb-6">El artículo solicitado no existe o fue retirado del catálogo.</p>
          <a href="./News.html" class="inline-flex items-center px-5 py-2.5 rounded-xl bg-sky-600 text-white font-semibold hover:bg-sky-700">
            Volver a Sala de Prensa
          </a>
        </div>`;
      return;
    }

    const n = detailData.noticia;
    const detailImgSrc = escapeHtml(n.imagen_principal || 'assets/images/brand/logo-grupo-nouma.jpeg');
    document.title = `${n.titulo} | Grupo Nouma`;
    articleContainer.innerHTML = `
      <div class="mb-6">
        <a href="./News.html" class="inline-flex items-center gap-2 text-sm font-semibold text-sky-700 hover:text-sky-900 mb-6">
          <svg aria-hidden="true" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18"></path>
          </svg>
          <span>Volver a todas las noticias</span>
        </a>
        <div class="flex flex-wrap items-center gap-3 mb-4">
          <span class="bg-sky-100 text-sky-800 text-xs font-bold uppercase tracking-wider px-3 py-1 rounded-full">
            ${escapeHtml(n.categoria)}
          </span>
          <span class="text-sm text-slate-500">${escapeHtml(formatFechaEs(n.fecha_publicacion))}</span>
          <span class="text-slate-300">•</span>
          <span class="text-sm font-medium text-slate-700">Por ${escapeHtml(n.autor)}</span>
        </div>
        <h1 class="text-3xl md:text-4xl font-extrabold text-slate-900 leading-tight mb-4">
          ${escapeHtml(n.titulo)}
        </h1>
        <p class="text-lg text-slate-600 leading-relaxed border-l-4 border-sky-500 pl-4 py-1">
          ${escapeHtml(n.resumen)}
        </p>
      </div>
      <div class="rounded-2xl overflow-hidden bg-slate-100 border border-slate-200 mb-8 max-h-[520px] flex items-center justify-center">
        <img src="./${detailImgSrc}" alt="${escapeHtml(n.titulo)}" width="1200" height="675"
             data-fallback-src="./assets/images/brand/logo-grupo-nouma.jpeg"
             class="w-full h-full object-cover max-h-[520px]" />
      </div>
      <div id="article-prose-body" class="article-prose max-w-none"></div>
    `;

    await safeSetHTML(document.getElementById('article-prose-body'), n.contenido);

    if (relatedGrid && Array.isArray(detailData.relacionadas)) {
      relatedGrid.innerHTML = detailData.relacionadas.map(renderNewsCard).join('');
    }
    return;
  }

  // Modo listado con filtro de categorías y búsqueda en tiempo real
  let allNews = await NOUMA_API.getNoticias({ limit: 100 });
  let selectedCat = '';
  let searchQuery = '';

  const categorias = Array.from(new Set(allNews.map((n) => n.categoria).filter(Boolean)));

  function renderPills() {
    if (!categoryBar) return;
    const pills = ['Todas', ...categorias];
    categoryBar.innerHTML = pills
      .map((cat) => {
        const val = cat === 'Todas' ? '' : cat;
        const active = selectedCat === val;
        return `<button type="button" data-cat="${escapeHtml(val)}" aria-pressed="${active}"
          class="${
            active
              ? 'bg-slate-900 text-white shadow-sm'
              : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
          } px-4 py-2 rounded-full text-xs font-semibold transition-all">
          ${escapeHtml(cat)}
        </button>`;
      })
      .join('');

    categoryBar.querySelectorAll('button').forEach((b) => {
      b.addEventListener('click', () => {
        selectedCat = b.getAttribute('data-cat') || '';
        renderPills();
        renderFiltered();
      });
    });
  }

  function renderFiltered() {
    if (!gridContainer) return;
    const filtered = allNews.filter((n) => {
      const okCat = !selectedCat || n.categoria === selectedCat;
      const term = searchQuery.toLowerCase();
      const okSearch =
        !term ||
        (n.titulo || '').toLowerCase().includes(term) ||
        (n.resumen || '').toLowerCase().includes(term);
      return okCat && okSearch;
    });

    if (!filtered.length) {
      gridContainer.innerHTML = `
        <div class="col-span-full bg-white rounded-2xl border border-slate-200 p-12 text-center">
          <p class="text-slate-600 font-medium">No se encontraron noticias que coincidan con su búsqueda.</p>
        </div>`;
      return;
    }
    gridContainer.innerHTML = filtered.map(renderNewsCard).join('');
  }

  renderPills();
  renderFiltered();

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      searchQuery = e.target.value.trim();
      renderFiltered();
    });
  }
}
