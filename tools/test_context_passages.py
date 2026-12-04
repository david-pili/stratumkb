"""Deterministic conservative Lua source-boundary expectations."""

import unittest
from stratumkb.context_passages import passage


class PassageBoundaries(unittest.TestCase):
    def test_nested_blocks_and_ignored_keywords(self):
        text = '''function M.write(name, value)
 if not name then return false end
 local s = "end function if"
 local t = [==[ end function ]==]
 --[=[ function fake() end ]=]
 dispatch(function()
  if value then
   for i=1,2 do while false do break end end
  elseif name then
   repeat value = false until true
  else
   do value = true end
  end
 end)
 return value
end
function M.after() end
'''
        self.assertEqual(passage(text, 'engine.lua', 'function M.write', 1)[:2], (1, 16))
        self.assertIn('resolved unit: Lua function', passage(text, 'engine.lua', 'function M.write', 1)[2])

    def test_declarations_inside_long_literals_are_context(self):
        for prefix, suffix in [('[=[\n', ']=]\n'), ('--[==[\n', ']==]\n')]:
            text = prefix + 'function M.fake()\nend\n' + suffix
            self.assertIn('anchor context', passage(text, 'x.lua', 'function M.fake', 2)[2])

    def test_uncertain_and_interior_anchors(self):
        for text in ['function M.bad()\n if x end\nend\n',
                     'function M.bad()\n local x = [=[end\n',
                     'function M.bad()\n local x = "end\nend\n']:
            self.assertIn('anchor context', passage(text, 'x.lua', 'function M.bad', 1)[2])
        self.assertIn('anchor context', passage('some prose\n', 'x.md', 'prose', 1)[2])


if __name__ == '__main__':
    unittest.main()
