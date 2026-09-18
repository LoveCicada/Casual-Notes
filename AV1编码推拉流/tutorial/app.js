(() => {
  const sections = [...document.querySelectorAll(".section[id]")];
  const links = [...document.querySelectorAll(".nav-list a")];
  const steps = [...document.querySelectorAll(".step")];
  const side = document.querySelector(".side");
  const toggle = document.querySelector(".mobile-toggle");

  const setActive = (id) => {
    links.forEach((a) => {
      a.classList.toggle("active", a.getAttribute("href") === `#${id}`);
    });
  };

  const spy = () => {
    let current = sections[0]?.id;
    const y = window.scrollY + 120;
    for (const s of sections) {
      if (s.offsetTop <= y) current = s.id;
    }
    if (current) setActive(current);
  };

  const reveal = () => {
    const bottom = window.scrollY + window.innerHeight * 0.9;
    steps.forEach((el) => {
      if (el.offsetTop < bottom) el.classList.add("in");
    });
  };

  window.addEventListener("scroll", () => {
    spy();
    reveal();
  }, { passive: true });

  links.forEach((a) => {
    a.addEventListener("click", () => {
      if (side?.classList.contains("open")) side.classList.remove("open");
    });
  });

  toggle?.addEventListener("click", () => {
    side?.classList.toggle("open");
  });

  spy();
  reveal();
})();
