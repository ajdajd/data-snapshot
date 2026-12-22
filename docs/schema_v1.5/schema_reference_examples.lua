local function is_json_example(block)
  return block and block.t == "CodeBlock" and block.classes:includes("json")
end

local function example_gallery(examples)
  local cards = pandoc.List()
  local compact = true

  for index, example in ipairs(examples) do
    local label = #examples == 1 and "Example" or ("Example %02d"):format(index)
    local caption = pandoc.Div({pandoc.Plain(label)}, {class = "example-card__label"})
    cards:insert(pandoc.Div({caption, example}, {class = "example-card"}))
    local _, line_breaks = example.text:gsub("\n", "")
    compact = compact and line_breaks < 12
  end

  local classes = {"example-gallery"}
  if compact then
    table.insert(classes, "example-gallery--compact")
  end
  return pandoc.Div(cards, pandoc.Attr("", classes))
end

function Pandoc(document)
  local blocks = pandoc.List()
  local index = 1

  while index <= #document.blocks do
    local block = document.blocks[index]
    local label = block.t == "Para"
      and #block.content == 1
      and block.content[1].t == "Strong"
      and pandoc.utils.stringify(block)

    if label == "Examples" and is_json_example(document.blocks[index + 1]) then
      blocks:insert(pandoc.RawBlock("html", '<p class="example-heading"><strong>Examples</strong></p>'))
      local examples = pandoc.List()
      while is_json_example(document.blocks[index + 1]) do
        index = index + 1
        examples:insert(document.blocks[index])
      end
      blocks:insert(example_gallery(examples))
    elseif label == "Definition" then
      blocks:insert(pandoc.RawBlock("html", '<p class="definition-heading"><strong>Definition</strong></p>'))
    else
      blocks:insert(block)
    end

    index = index + 1
  end

  document.blocks = blocks
  return document
end
