import React, { useEffect } from "react";

export const SvgIcons: React.FC = () => {
  useEffect(() => {
    fetch("/icons.svg")
      .then((res) => res.text())
      .then((svgText) => {
        const el = document.getElementById("svg-icons-container");
        if (el) el.innerHTML = svgText;
      })
      .catch((err) => console.warn("Failed to load icons.svg:", err));
  }, []);

  return <div id="svg-icons-container" style={{ display: "none" }} />;
};

interface IconProps {
  name: string;
  className?: string;
  style?: React.CSSProperties;
}

export const Icon: React.FC<IconProps> = ({ name, className = "", style }) => {
  return (
    <svg className={className} aria-hidden="true" style={{ width: "1em", height: "1em", ...style }}>
      <use href={`#icon-${name}`} />
    </svg>
  );
};
